"""JeffSUN.AI — a rules engine encoding Jeff Sun's (@jfsrev) public trading framework.

Source material (public):
- https://jfsrev.substack.com/p/my-trading-tools-process-routine  (paywalled — excerpt only)
- https://substack.com/@jfsrev/note/c-173423660                    ("Full 15 Execution Hard Rules")
- https://x.com/jfsrev                                              (public tweets)

Rules #5–#10 and #15 of the 15 Execution Hard Rules are not in the public domain
and are intentionally left as TODO stubs.
"""

from .rules import RULES, evaluate

__all__ = ["RULES", "evaluate"]
