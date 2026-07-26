"""The normal Reddit pipeline must not require heavyweight AI packages."""

import ast
from pathlib import Path


def test_optional_heavy_imports_are_lazy():
    for filename in ("reddit/subreddit.py", "utils/subreddit.py"):
        source = Path(filename).read_text(encoding="utf-8")
        tree = ast.parse(source)
        top_level_imports = [
            node
            for node in tree.body
            if isinstance(node, (ast.Import, ast.ImportFrom))
        ]

        assert not any(
            isinstance(node, ast.ImportFrom)
            and node.module in {"utils.ai_methods", "utils.posttextparser"}
            for node in top_level_imports
        )
