import ast
import io
import sys
import tokenize
from pathlib import Path

STRING_STATEMENT = "string statement (docstring or string used as comment)"


def find_violations(source: bytes) -> list[tuple[int, int, str, str]]:
    found = [
        (tok.start[0], tok.start[1], "NC001", f"comment: {tok.string}")
        for tok in tokenize.tokenize(io.BytesIO(source).readline)
        if tok.type == tokenize.COMMENT
    ]
    found.extend(
        (node.lineno, node.col_offset, "NC002", STRING_STATEMENT)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )
    return sorted(found)


def main(paths: list[str]) -> int:
    status = 0
    for name in paths:
        try:
            violations = find_violations(Path(name).read_bytes())
        except (SyntaxError, tokenize.TokenError) as error:
            sys.stdout.write(f"{name}: NC000 cannot parse: {error}\n")
            return 2
        for line, col, code, message in violations:
            sys.stdout.write(f"{name}:{line}:{col + 1}: {code} {message}\n")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
