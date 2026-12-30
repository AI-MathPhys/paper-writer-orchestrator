"""Checked source blocks. Never ask the Lean compiler to import generated files."""
import re

from . import exploration
from .common import check, write

# Use the trusted parser's UTF-8 offsets, never heuristic line boundaries.
# Only proof bodies can be hidden from an agent. All definitions, hypotheses
# and statements remain verbatim. Lean checks the full source every time.
_SPANS = """
      if cmd.isOfKind ``Lean.Parser.Command.declaration then
        let decl := cmd[1]
        if decl.isOfKind ``Lean.Parser.Command.theorem then
          let val := decl[3]
          if val.isOfKind ``Lean.Parser.Command.declValSimple then
            if let some start := val.getPos? then
              if let some stop := val.getTailPos? then
                IO.println s!"PWO body {start.byteIdx} {stop.byteIdx}"
"""


def instrument(source):
    needle = "      inspectTree cmd allowed\n"
    check(source.count(needle) == 1, "Unexpected Lean checker layout")
    return source.replace(needle, needle + _SPANS)


def interface(source, header, output):
    body = source[len(header):].encode()
    skipped = header.count("\n")
    parts = [header]
    pos = 0
    for a, b in re.findall(r"^PWO body (\d+) (\d+)$", output, re.M):
        start, end = int(a)-skipped, int(b)-skipped
        check(pos <= start < end <= len(body) and body[start:start+2] == b":=",
              "Invalid checked proof offsets")
        parts.extend((body[pos:start].decode(), "/- kernel-checked proof omitted -/"))
        pos = end
    return "".join(parts) + body[pos:].decode()


def persist(path, prefix, draft, interface):
    """Each block is an immutable source fragment, concatenated by the host."""
    source = draft["source"]
    check(source.startswith(prefix), "A frozen Lean declaration changed")
    block = path/"part.lean"
    fragment = source[len(prefix):]
    if block.exists():
        check(block.read_bytes() == fragment.encode(), "Changed Lean source block")
    else:
        write(block, fragment)
    return dict(source=source, declarations=draft["declarations"], interface=interface,
                sha256=exploration._hash(source))


def repair_context(packet, frozen):
    draft = packet["current"]
    check(draft["source"].startswith(frozen["source"]), "Changed checked Lean prefix")
    tail = draft["source"][len(frozen["source"]):]
    return dict(packet, current=dict(draft, source=tail),
                checked_prefix=frozen["interface"], prefix_hash=frozen["sha256"],
                instructions=(
                    "The host already provides all imports, the foundation and the earlier declarations "
                    "in checked_prefix. Its theorem bodies alone may be hidden. Edit ONLY current.source, "
                    "the extension after that prefix. For an empty extension use one edit with old empty "
                    "and new beginning with a newline. Reopen closed namespaces as needed. Never import "
                    "anything or remove an earlier declaration. If a definition needs revision introduce "
                    "a corrected version under a fresh name and prove the intended theorem against it. "
                    "Add one manageable proof step at a time, naming all added theorems."))
