# -*- coding: utf-8 -*-
"""Автоматическая проверка плагинов перед модерацией. Ловит очевидно опасный код (через AST, не строки)."""
import ast

FORBIDDEN_MODULES = {"socket", "subprocess", "urllib", "http", "requests", "ctypes", "multiprocessing",
                     "pickle", "marshal", "shutil", "ftplib", "smtplib", "telnetlib", "winreg"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "breakpoint"}
FORBIDDEN_ATTRS = {("os", "system"), ("os", "popen"), ("os", "remove"), ("os", "rmdir"), ("os", "unlink"),
                   ("os", "startfile"), ("os", "execv"), ("os", "spawnl")}
REQUIRED = ("lint", "transform")


def check_source(source: str):
    """Возвращает список проблем. Пустой список — плагин прошёл автоматические проверки."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [f"синтаксическая ошибка: {e.msg} (строка {e.lineno})"]
    problems = []
    meta = None
    funcs = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in FORBIDDEN_MODULES:
                    problems.append(f"запрещённый импорт: {a.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in FORBIDDEN_MODULES:
                problems.append(f"запрещённый импорт: {node.module}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                problems.append(f"запрещённый вызов: {node.func.id}()")
            if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                if (node.func.value.id, node.func.attr) in FORBIDDEN_ATTRS:
                    problems.append(f"запрещённый вызов: {node.func.value.id}.{node.func.attr}()")
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            if (node.value.id, node.attr) in FORBIDDEN_ATTRS:
                problems.append(f"запрещённый доступ: {node.value.id}.{node.attr}")
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PLUGIN" for t in node.targets):
            try:
                meta = ast.literal_eval(node.value)
            except ValueError:
                meta = None
        if isinstance(node, ast.FunctionDef):
            funcs.add(node.name)
    if not isinstance(meta, dict):
        problems.append("нет словаря PLUGIN с литералами")
    if not any(f in funcs for f in REQUIRED):
        problems.append("нет функции lint(text) или transform(text)")
    return problems
