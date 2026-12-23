"""A publisher that obeys the gate. It is a dry run: "publishing" writes one file into a local folder.

    python examples/dry_run_publisher.py --rules R --platform P --caption FILE --outbox FOLDER

It publishes only if the gate ended by itself with exit code 0 and printed exactly one line, GATE PASS
with the sha256 of the text held here. Anything else (a failed rule, a crash, a timeout, output it cannot
read) publishes nothing. Exit 0: published. 1: the gate refused. 2: no clear answer, or it could not be
written. First comments are not handled. To use it for real, replace write_to_outbox, and decide there
what to do when the answer of the platform is lost: a retry can post twice.
"""
import argparse, hashlib, os, pathlib, re, subprocess, sys, tempfile

GATE = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "postgate.py")]


class NotPublished(Exception):
    def __init__(self, code, why):
        super().__init__(why)
        self.code = code


def ask_gate(gate, args, text, timeout):
    """Return only if the gate passed this text; otherwise raise NotPublished."""
    with tempfile.TemporaryDirectory() as d:
        copy = os.path.join(d, "caption.txt")       # the gate reads our copy, so a later edit cannot matter
        with open(copy, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        with open(os.path.join(d, "out"), "w+b") as out, open(os.path.join(d, "err"), "w+b") as err:
            try:
                rc = subprocess.run(gate + args + ["--caption", copy], stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                    timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                raise NotPublished(2, "the gate gave no answer in %g seconds" % timeout)
            except OSError as e:
                raise NotPublished(2, "the gate could not be started: %s" % e)
            out.seek(0)
            err.seek(0)
            said, errors = ("\n".join(f.read().decode("utf-8", "replace").splitlines()).strip() for f in (out, err))
    if rc != 0:
        refused = rc == 1 and said.startswith("GATE FAIL ")       # a Python program that crashes also ends with 1
        raise NotPublished(1 if refused else 2, "the gate ended with exit code %d\n%s" % (rc, said + errors))
    m = re.fullmatch(r"GATE PASS [0-9a-f]{12}  caption sha ([0-9a-f]{64})", said)
    if not m or m.group(1) != hashlib.sha256(text.strip().encode("utf-8")).hexdigest():
        raise NotPublished(2, "exit code 0, but no GATE PASS for this text")


def write_to_outbox(outbox, platform, text):
    """One file per platform and text; an existing one is never written again."""
    os.makedirs(outbox, exist_ok=True)
    name = "%s-%s.txt" % (re.sub(r"\W", "_", platform.lower()), hashlib.sha256(text.encode("utf-8")).hexdigest())
    path = os.path.join(outbox, name)
    try:
        f = open(path, "x", encoding="utf-8", newline="")
    except FileExistsError:
        raise NotPublished(2, "this text is already in the outbox")
    try:
        with f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:           # also Ctrl-C: half a file is not a post
        os.remove(path)
        raise
    return path


def main(argv=None, gate=GATE):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    for name in ("--rules", "--platform", "--caption", "--outbox"):
        ap.add_argument(name, required=True)
    ap.add_argument("--approvals")
    ap.add_argument("--receipts")
    ap.add_argument("--timeout", type=float, default=30.0, help="seconds to wait for the gate (default 30)")
    ns = ap.parse_args(argv)
    args = ["--rules", ns.rules, "--platform", ns.platform]
    for name in ("approvals", "receipts"):
        if getattr(ns, name) is not None:
            args += ["--" + name, getattr(ns, name)]
    try:
        text = pathlib.Path(ns.caption).read_text(encoding="utf-8-sig")     # as the gate reads it
        ask_gate(gate, args, text, ns.timeout)
        write_to_outbox(ns.outbox, ns.platform, text)
    except NotPublished as e:
        print("NOT PUBLISHED: %s" % e)
        return e.code
    except (OSError, ValueError) as e:
        print("NOT PUBLISHED: %s" % e)
        return 2
    print("PUBLISHED (dry run): 1 file in %s" % ns.outbox)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")       # a console that lacks a character is no reason to crash
    sys.exit(main())
