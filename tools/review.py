"""静态检查常量真循环。只读取源文件，不导入应用。"""

import ast
import sys
import tokenize
from pathlib import Path


class LoopCheck(ast.NodeVisitor):
    def __init__(self):
        self.issues = []
        self.in_async = False
        self.current = None

    def visit_AsyncFunctionDef(self, node):
        self.function(node, True)

    def visit_FunctionDef(self, node):
        self.function(node, False)

    def function(self, node, asynchronous):
        previous = self.in_async, self.current
        self.in_async, self.current = asynchronous, None
        self.generic_visit(node)
        self.in_async, self.current = previous

    def visit_Lambda(self, node):
        pass

    def visit_While(self, node):
        self.loop(node, isinstance(node.test, ast.Constant) and bool(node.test.value))

    def visit_For(self, node):
        self.loop(node, False)

    visit_AsyncFor = visit_For

    def loop(self, node, infinite):
        previous = self.current
        self.current = node
        exits, waits = self.exits, self.waits
        self.exits, self.waits = set(), set()
        for child in node.body:
            self.visit(child)
        if infinite and not self.exits:
            code = "PARK002" if self.waits else "PARK001"
            if self.in_async and not self.waits:
                msg = "恒真循环缺少退出路径和异步等待，会阻塞事件循环。请移除循环或设置可达的退出条件。"
            elif self.waits:
                msg = "异步循环没有显式出口，请核实是否为预期的常驻任务。"
            else:
                msg = "恒真循环没有显式出口，请检查 break、return 或异常退出条件。"
            self.issues.append((node.lineno, node.col_offset + 1, code, msg))
        if not infinite:
            exits.update(n for n in self.exits if not isinstance(n, ast.Break))
            waits.update(self.waits)
        self.exits, self.waits = exits, waits
        self.current = previous
        for child in node.orelse:
            self.visit(child)

    def visit_If(self, node):
        if isinstance(node.test, ast.Constant):
            for child in node.body if node.test.value else node.orelse:
                self.visit(child)
        else:
            self.generic_visit(node)

    def visit_Break(self, node):
        if self.current:
            self.exits.add(node)

    def visit_Return(self, node):
        if self.current:
            self.exits.add(node)
        self.generic_visit(node)

    visit_Raise = visit_Return

    def visit_Await(self, node):
        if self.current:
            self.waits.add(node)
        self.generic_visit(node)

    visit_AsyncWith = visit_Await

    def scan(self, source):
        self.exits, self.waits = set(), set()
        self.visit(ast.parse(source))
        return self.issues


def main():
    failed = False
    sys.stdout.reconfigure(encoding="utf-8")
    for root in sys.argv[1:] or ["app", "mock_platform", "platform_contracts.py"]:
        path = Path(root)
        for file in sorted(path.rglob("*.py")) if path.is_dir() else [path]:
            with tokenize.open(file) as stream:
                issues = LoopCheck().scan(stream.read())
            for line, col, code, message in issues:
                fatal = code == "PARK001"
                failed |= fatal
                level = "error" if fatal else "warning"
                print(
                    f"::{level} file={file.as_posix()},line={line},col={col},title={code}::{message}"
                )
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

