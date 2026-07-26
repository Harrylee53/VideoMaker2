"""Story Mode remains usable when optional spaCy assets are absent."""

import builtins

from utils.posttextparser import posttextparser


def test_story_splitter_falls_back_without_spacy(monkeypatch):
    real_import = builtins.__import__

    def without_spacy(name, *args, **kwargs):
        if name == "spacy":
            raise ImportError("optional")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_spacy)

    assert posttextparser("First sentence. Second sentence! Final question?") == [
        "First sentence.", "Second sentence!", "Final question?"
    ]
