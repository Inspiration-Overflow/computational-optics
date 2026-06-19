import ast

import matplotlib.pyplot as plt

from optics_examples.markdown_code import iter_python_blocks, optiland_python_blocks


def test_all_python_blocks_parse():
    failures = []
    for block in iter_python_blocks():
        try:
            ast.parse(block.code)
        except SyntaxError as exc:
            failures.append(
                f"{block.chapter_name}: fence {block.index}, line {block.start_line}: {exc.msg}"
            )
    assert failures == []


def test_optiland_blocks_are_identified_for_adapter_review():
    blocks = optiland_python_blocks()
    locations = {(block.chapter_name, block.start_line) for block in blocks}
    assert ("chapter-01.md", 196) in locations
    assert ("chapter-07.md", 1183) in locations
    assert ("chapter-09.md", 1174) in locations
    assert len(blocks) >= 8


def test_optiland_python_blocks_execute_in_isolation():
    failures = []
    original_show = plt.show
    plt.show = lambda *args, **kwargs: None
    try:
        for block in optiland_python_blocks():
            namespace = {"__name__": "__main__"}
            try:
                exec(block.code, namespace, namespace)
            except Exception as exc:
                failures.append(
                    f"{block.chapter_name}: fence {block.index}, line {block.start_line}: "
                    f"{type(exc).__name__}: {exc}"
                )
            finally:
                plt.close("all")
    finally:
        plt.show = original_show
    assert failures == []
