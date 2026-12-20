"""Minimal AST overlay for the pinned, closed xLAM proposal.

Source is verified by vllm_xlam_streaming.source before this overlay runs.
No source files or installations are changed outside the experiment.
"""
import ast


def repair_empty_argument_lookup(tree: ast.Module) -> ast.Module:
    """Use the indexed argument path and the native shared finalizer ledger.

    The shortcut searches the entire buffer, then assigns its result to the
    current tool regardless of which name matched. The ordinary indexed
    argument path already handles empty objects, including whitespace and
    the existing completion/streaming state transitions.
    """
    matches = [
        method
        for cls in tree.body
        if isinstance(cls, ast.ClassDef) and cls.name == "xLAMToolParser"
        for method in cls.body
        if isinstance(method, ast.FunctionDef)
        and method.name == "extract_tool_calls_streaming"
    ]
    if len(matches) != 1:
        raise ValueError("unexpected pinned streaming method")
    candidates = []
    for node in ast.walk(matches[0]):
        if not isinstance(node, ast.While):
            continue
        for index, stmt in enumerate(node.body):
            if (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and stmt.targets[0].id == "empty_args_pattern"):
                candidates.append((node, index))
    if len(candidates) != 1:
        raise ValueError("unexpected pinned empty-argument shortcut")
    loop, index = candidates[0]
    block = loop.body[index:index + 4]
    if (len(block) != 4 or not isinstance(block[1], ast.Assign)
            or len(block[1].targets) != 1
            or not isinstance(block[1].targets[0], ast.Name)
            or block[1].targets[0].id != "empty_args_match"
            or not isinstance(block[2], ast.If)
            or not isinstance(block[3], ast.Assign)
            or len(block[3].targets) != 1
            or not isinstance(block[3].targets[0], ast.Name)
            or block[3].targets[0].id != "args_text"):
        raise ValueError("pinned shortcut shape changed")
    del loop.body[index:index + 3]

    # The base ToolParser's finalizer reads streamed_args_for_tool, but
    # xLAM tracks streamed_args independently. Preserve one shared list.
    initializers = [
        method for cls in tree.body
        if isinstance(cls, ast.ClassDef) and cls.name == "xLAMToolParser"
        for method in cls.body
        if isinstance(method, ast.FunctionDef) and method.name == "__init__"
    ]
    if len(initializers) != 1:
        raise ValueError("unexpected pinned parser initializer")
    assignments = [
        stmt for stmt in initializers[0].body
        if isinstance(stmt, ast.AnnAssign)
        and isinstance(stmt.target, ast.Attribute)
        and isinstance(stmt.target.value, ast.Name)
        and stmt.target.value.id == "self"
        and stmt.target.attr == "streamed_args"
    ]
    if (len(assignments) != 1 or not isinstance(assignments[0].value, ast.List)
            or assignments[0].value.elts):
        raise ValueError("unexpected pinned streamed argument initializer")
    assignments[0].value = ast.Attribute(
        value=ast.Name(id="self", ctx=ast.Load()),
        attr="streamed_args_for_tool",
        ctx=ast.Load(),
    )
    return tree
