from __future__ import annotations

from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from qblparser.qbl_schema.formula_functions import (
    SPECIAL,
    VARIABLE_TYPES,
    canonical_name,
    overloads,
    replacement_for,
    FUNCTIONS,
)

ANY = "any"
NULL = "null"

DISPLAY = {"DateTime": "Date/Time"}


def _show(type_name: str) -> str:
    return DISPLAY.get(type_name, type_name)


class FormulaSyntaxError(Exception):
    pass


Finding = Tuple[str, str]


class Token:
    __slots__ = ("kind", "value", "pos")

    def __init__(self, kind: str, value: str, pos: int):
        self.kind = kind
        self.value = value
        self.pos = pos

    def __repr__(self) -> str:
        return f"Token({self.kind}, {self.value!r})"


_TWO_CHAR = {"<>", "!=", "<=", ">="}
_ONE_CHAR = set("+-*/^&=<>(),;")

_FOREIGN = (
    ("&&", "'&&' is not an operator; use 'and'"),
    ("||", "'||' is not an operator; use 'or'"),
    ("==", "'==' is not an operator; use '='"),
    ("**", "'**' is not an operator; use '^'"),
    ("/*", "'/* */' comments are not valid; use '//' to the end of the line"),
)


def tokenize(text: str) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in " \t\r\n\f\v ":
            i += 1
            continue
        if text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end == -1 else end + 1
            continue
        for seq, message in _FOREIGN:
            if text.startswith(seq, i):
                raise FormulaSyntaxError(message)
        if ch == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise FormulaSyntaxError("a text value opened with '\"' is never closed")
            tokens.append(Token("STR", text[i + 1:j], i))
            i = j + 1
            continue
        if ch == "'":
            raise FormulaSyntaxError(
                "text in single quotes is not valid; use double quotes "
                "(single quotes are fine inside a double-quoted value)")
        if ch == "[":
            j = text.find("]", i + 1)
            nxt = text.find("[", i + 1)
            if j == -1 or (nxt != -1 and nxt < j):
                raise FormulaSyntaxError("a field reference opened with '[' is never closed")
            tokens.append(Token("FIELD", text[i + 1:j].strip(), i))
            i = j + 1
            continue
        if ch == "]":
            raise FormulaSyntaxError("']' without a matching '['")
        if ch == "{" or ch == "}":
            raise FormulaSyntaxError(
                "braces are not valid in a formula; fields are written [Field Name], "
                "and query text goes inside double quotes")
        if ch == "$":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            if j == i + 1:
                raise FormulaSyntaxError("'$' must be followed by a variable name")
            tokens.append(Token("VAR", text[i + 1:j], i))
            i = j
            continue
        if ch.isdigit() or (ch == "." and i + 1 < n and text[i + 1].isdigit()):
            j = i
            while j < n and text[j].isdigit():
                j += 1
            if j < n and text[j] == ".":
                j += 1
                while j < n and text[j].isdigit():
                    j += 1
            tokens.append(Token("NUM", text[i:j], i))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            tokens.append(Token("IDENT", text[i:j], i))
            i = j
            continue
        pair = text[i:i + 2]
        if pair in _TWO_CHAR:
            tokens.append(Token("OP", pair, i))
            i += 2
            continue
        if ch == "!":
            raise FormulaSyntaxError("'!' is not an operator; use 'not'")
        if ch == "?":
            raise FormulaSyntaxError("'cond ? a : b' is not valid; use If(cond, a, b)")
        if ch == "%":
            raise FormulaSyntaxError("'%' is not an operator; use Mod(x, y)")
        if ch in _ONE_CHAR:
            tokens.append(Token("OP", ch, i))
            i += 1
            continue
        raise FormulaSyntaxError(f"the character {ch!r} is not valid here")
    tokens.append(Token("EOF", "", n))
    return tokens


_KEYWORDS = {"and", "or", "not", "true", "false", "null", "var"}


class _Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.i = 0
        self.declared: Dict[str, str] = {}
        self.decls: List[Tuple[str, str, tuple]] = []

    def peek(self, offset: int = 0) -> Token:
        return self.tokens[min(self.i + offset, len(self.tokens) - 1)]

    def take(self) -> Token:
        token = self.tokens[self.i]
        self.i += 1
        return token

    def at_op(self, *ops: str) -> bool:
        token = self.peek()
        return token.kind == "OP" and token.value in ops

    def at_word(self, *words: str) -> bool:
        token = self.peek()
        return token.kind == "IDENT" and token.value.lower() in words

    def expect_op(self, op: str, context: str) -> None:
        if not self.at_op(op):
            raise FormulaSyntaxError(f"expected '{op}' {context}, found {self._describe(self.peek())}")
        self.take()

    @staticmethod
    def _describe(token: Token) -> str:
        if token.kind == "EOF":
            return "the end of the formula"
        if token.kind == "STR":
            return "a text value"
        if token.kind == "FIELD":
            return f"[{token.value}]"
        return f"'{token.value}'"

    def program(self) -> Optional[tuple]:
        if self.peek().kind == "EOF":
            return None
        while self.at_word("var"):
            self.declaration()
        expr = self.expr()
        while self.at_op(";"):
            self.take()
        if self.peek().kind != "EOF":
            raise FormulaSyntaxError(
                f"unexpected {self._describe(self.peek())} after a complete expression; "
                "a formula is one expression (a missing operator or comma?)")
        return expr

    def declaration(self) -> None:
        self.take()
        type_token = self.peek()
        if type_token.kind != "IDENT":
            raise FormulaSyntaxError("a variable declaration must be 'var <type> <name> = <value>;'")
        after = self.peek(1)
        if after.kind == "OP" and after.value == "=":
            raise FormulaSyntaxError(
                f"'var {type_token.value} = ...' has no type; write "
                f"'var text {type_token.value} = ...' (or number, bool, date, ...)")
        declared_type = VARIABLE_TYPES.get(type_token.value.lower())
        if declared_type is None:
            raise FormulaSyntaxError(
                f"'{type_token.value}' is not a variable type; use one of "
                + ", ".join(sorted(VARIABLE_TYPES)))
        self.take()
        name_token = self.take()
        if name_token.kind != "IDENT":
            raise FormulaSyntaxError("a variable declaration needs a name after its type")
        name = name_token.value
        if name.lower() in self.declared:
            raise FormulaSyntaxError(f"the variable '{name}' is declared more than once")
        self.expect_op("=", f"after 'var {type_token.value} {name}'")
        value = self.expr()
        self.expect_op(";", f"to end the declaration of '{name}'")
        self.declared[name.lower()] = declared_type
        self.decls.append((name, declared_type, value))

    def expr(self) -> tuple:
        return self.or_expr()

    def or_expr(self) -> tuple:
        left = self.and_expr()
        while self.at_word("or"):
            self.take()
            left = ("bin", "or", left, self.and_expr())
        return left

    def and_expr(self) -> tuple:
        left = self.not_expr()
        while self.at_word("and"):
            self.take()
            left = ("bin", "and", left, self.not_expr())
        return left

    def not_expr(self) -> tuple:
        if self.at_word("not"):
            self.take()
            return ("unary", "not", self.not_expr())
        return self.comparison()

    def comparison(self) -> tuple:
        left = self.concat()
        while self.at_op("=", "<>", "!=", "<", "<=", ">", ">="):
            op = self.take().value
            left = ("bin", op, left, self.concat())
        return left

    def concat(self) -> tuple:
        left = self.additive()
        while self.at_op("&"):
            self.take()
            left = ("bin", "&", left, self.additive())
        return left

    def additive(self) -> tuple:
        left = self.term()
        while self.at_op("+", "-"):
            op = self.take().value
            left = ("bin", op, left, self.term())
        return left

    def term(self) -> tuple:
        left = self.power()
        while self.at_op("*", "/"):
            op = self.take().value
            left = ("bin", op, left, self.power())
        return left

    def power(self) -> tuple:
        base = self.unary()
        if self.at_op("^"):
            self.take()
            return ("bin", "^", base, self.power())
        return base

    def unary(self) -> tuple:
        if self.at_op("-", "+"):
            op = self.take().value
            return ("unary", op, self.unary())
        if self.at_word("not"):
            self.take()
            return ("unary", "not", self.unary())
        return self.primary()

    def primary(self) -> tuple:
        token = self.peek()
        if token.kind == "STR":
            self.take()
            return ("lit", "Text")
        if token.kind == "NUM":
            self.take()
            return ("lit", "Number", token.value)
        if token.kind == "FIELD":
            self.take()
            return ("field", token.value)
        if token.kind == "VAR":
            self.take()
            if token.value.lower() not in self.declared:
                raise FormulaSyntaxError(f"'${token.value}' is used but never declared with 'var'")
            return ("var", token.value.lower())
        if token.kind == "OP" and token.value == "(":
            self.take()
            inner = self.expr()
            self.expect_op(")", "to close '('")
            return inner
        if token.kind == "IDENT":
            word = token.value.lower()
            if word in ("true", "false"):
                self.take()
                return ("lit", "Boolean")
            if word == "null":
                self.take()
                return ("lit", NULL)
            if word in ("and", "or"):
                raise FormulaSyntaxError(f"'{token.value}' needs a value on its left")
            if word == "var":
                raise FormulaSyntaxError("'var' declarations must all come before the formula's expression")
            nxt = self.peek(1)
            if nxt.kind == "OP" and nxt.value == "(":
                self.take()
                self.take()
                args: List[tuple] = []
                if not self.at_op(")"):
                    args.append(self.expr())
                    while self.at_op(","):
                        self.take()
                        args.append(self.expr())
                self.expect_op(")", f"to close the call to {token.value}(")
                return ("call", token.value, args)
            if word in self.declared:
                raise FormulaSyntaxError(f"the variable '{token.value}' must be written '${token.value}'")
            raise FormulaSyntaxError(
                f"'{token.value}' is not a value; a field is written [{token.value}], "
                f"a function call needs parentheses, and a variable needs '$'")
        raise FormulaSyntaxError(f"expected a value, found {self._describe(token)}")


_ADD = {
    ("Number", "Number"): "Number",
    ("Duration", "Duration"): "Duration",
    ("Date", "Duration"): "Date",
    ("Duration", "Date"): "Date",
    ("DateTime", "Duration"): "DateTime",
    ("Duration", "DateTime"): "DateTime",
    ("TimeOfDay", "Duration"): "TimeOfDay",
    ("Duration", "TimeOfDay"): "TimeOfDay",
}
_SUB = {
    ("Number", "Number"): "Number",
    ("Duration", "Duration"): "Duration",
    ("Date", "Date"): "Duration",
    ("DateTime", "DateTime"): "Duration",
    ("Date", "Duration"): "Date",
    ("DateTime", "Duration"): "DateTime",
    ("TimeOfDay", "TimeOfDay"): "Duration",
    ("TimeOfDay", "Duration"): "TimeOfDay",
}
_MUL = {
    ("Number", "Number"): "Number",
    ("Duration", "Number"): "Duration",
    ("Number", "Duration"): "Duration",
}
_DIV = {
    ("Number", "Number"): "Number",
    ("Duration", "Number"): "Duration",
    ("Duration", "Duration"): "Number",
}
_POW = {("Number", "Number"): "Number"}
_ARITHMETIC = {"+": _ADD, "-": _SUB, "*": _MUL, "/": _DIV, "^": _POW}


def _known(type_name: str) -> bool:
    return type_name not in (ANY, NULL)


class _Checker:
    def __init__(self, fields: Mapping[str, Optional[str]], variables: Dict[str, str]):
        self.fields = fields
        self.variables = variables
        self.findings: List[Finding] = []

    def add(self, code: str, message: str) -> None:
        if (code, message) not in self.findings:
            self.findings.append((code, message))

    def type_of(self, node: tuple) -> str:
        kind = node[0]
        if kind == "lit":
            return node[1]
        if kind == "field":
            label = node[1]
            if label.startswith("_DBID_") or label == "_APP_ID_":
                return "Text"
            if label[:5].lower() == "_fid_":
                label = "_fid_" + label[5:].strip()
            found = self.fields.get(label)
            return found or ANY
        if kind == "var":
            return self.variables.get(node[1], ANY)
        if kind == "unary":
            return self.unary(node[1], self.type_of(node[2]))
        if kind == "bin":
            return self.binary(node[1], node[2], node[3])
        if kind == "call":
            return self.call(node[1], node[2])
        return ANY

    def unary(self, op: str, operand: str) -> str:
        if op == "not":
            if _known(operand) and operand != "Boolean":
                self.add("FML005", f"'not' needs a Boolean, and is given a {_show(operand)}")
            return "Boolean"
        if _known(operand) and operand not in ("Number", "Duration"):
            self.add("FML005", f"'{op}' cannot be applied to a {_show(operand)}")
            return ANY
        return operand if _known(operand) else ANY

    def binary(self, op: str, left_node: tuple, right_node: tuple) -> str:
        left = self.type_of(left_node)
        right = self.type_of(right_node)
        if op in ("and", "or"):
            for side in (left, right):
                if _known(side) and side != "Boolean":
                    self.add("FML005", f"'{op}' needs Boolean values on both sides, and is given a {_show(side)}")
            return "Boolean"
        if op == "&":
            for side in (left, right):
                if side == "User":
                    self.add("FML007", "'&' with a User value joins it as blank; "
                             "use UserToName(...) or UserToEmail(...)")
            return "Text"
        if op in ("=", "<>", "!=", "<", "<=", ">", ">="):
            if _known(left) and _known(right) and left != right:
                hint = ""
                if {left, right} == {"Date", "DateTime"}:
                    hint = "; wrap the Date/Time side in ToDate(...) (Now() is Date/Time, Today() is Date)"
                self.add("FML005", f"'{op}' compares a {_show(left)} with a {_show(right)}{hint}")
            return "Boolean"
        table = _ARITHMETIC[op]
        if not (_known(left) and _known(right)):
            return ANY
        result = table.get((left, right))
        if result is None:
            hint = ""
            if op == "+" and "Text" in (left, right):
                hint = "; join text with '&'"
            elif {left, right} == {"Date", "DateTime"}:
                hint = "; convert with ToDate(...) or ToTimestamp(...) first"
            elif op in ("+", "-") and "Number" in (left, right) and (
                    {left, right} & {"Date", "DateTime", "TimeOfDay"}):
                hint = "; add a Duration such as Days(n)"
            self.add("FML005", f"'{op}' cannot combine a {_show(left)} and a {_show(right)}{hint}")
            return ANY
        return result


    def call(self, name: str, args: Sequence[tuple]) -> str:
        canonical = canonical_name(name)
        if canonical is None:
            replacement = replacement_for(name)
            if replacement:
                self.add("FML004", f"calls {name}(), which Quickbase does not have; write {replacement}")
            else:
                self.add("FML004", f"calls {name}(), which is not one of the "
                         f"{len(FUNCTIONS)} functions Quickbase formulas have")
            for arg in args:
                self.type_of(arg)
            return ANY
        types = [self.type_of(arg) for arg in args]
        if FUNCTIONS[canonical] == (SPECIAL,):
            if canonical == "If":
                return self.if_call(types)
            return self.case_call(types)
        result = self.match(canonical, types)
        self.silent_mistakes(canonical, args, types)
        return result

    def results_agree(self, function: str, results: Sequence[str]) -> str:
        first = next((t for t in results if _known(t)), None)
        if first is None:
            return ANY
        for other in results:
            if _known(other) and other != first:
                self.add("FML005", f"{function}() returns a {_show(first)} in one branch "
                         f"and a {_show(other)} in another; every result must be one type")
                return ANY
        return first

    def if_call(self, types: List[str]) -> str:
        if len(types) < 2:
            self.add("FML005", "If() needs at least a condition and a result")
            return ANY
        pairs = len(types) // 2
        results = []
        for index in range(pairs):
            condition = types[2 * index]
            if _known(condition) and condition != "Boolean":
                self.add("FML005", f"If() condition {index + 1} is a {_show(condition)}, not a Boolean")
            results.append(types[2 * index + 1])
        if len(types) % 2:
            results.append(types[-1])
        return self.results_agree("If", results)

    def case_call(self, types: List[str]) -> str:
        if len(types) < 3:
            self.add("FML005", "Case() needs a value, then at least one candidate and result")
            return ANY
        subject = types[0]
        rest = types[1:]
        pairs = len(rest) // 2
        results = []
        for index in range(pairs):
            candidate = rest[2 * index]
            if _known(subject) and _known(candidate) and candidate != subject:
                self.add("FML005", f"Case() compares a {_show(subject)} with the "
                         f"{_show(candidate)} candidate {index + 1}")
            results.append(rest[2 * index + 1])
        if len(rest) % 2:
            results.append(rest[-1])
        return self.results_agree("Case", results)

    def match(self, canonical: str, types: List[str]) -> str:
        options = overloads(canonical)
        fits_arity = [o for o in options if self._arity_fits(o, len(types))]
        if not fits_arity:
            expected = " or ".join(sorted({o.arity() for o in options}))
            self.add("FML005", f"{canonical}() takes {expected} argument(s), and is given {len(types)}"
                     + self._signatures(canonical))
            return ANY
        returns = []
        for overload in fits_arity:
            bound = self._bind(overload, types)
            if bound is not False:
                returns.append(bound)
        if not returns:
            given = ", ".join(_show(t) if _known(t) else "?" for t in types)
            self.add("FML005", f"{canonical}() does not accept ({given})" + self._signatures(canonical))
            return ANY
        distinct = set(returns)
        if len(distinct) == 1:
            return distinct.pop()
        return ANY

    @staticmethod
    def _arity_fits(overload, count: int) -> bool:
        fixed = len(overload.args)
        if overload.repeats:
            return count >= fixed
        return count == fixed

    @staticmethod
    def _bind(overload, types: List[str]):
        bound: Optional[str] = None
        for index, given in enumerate(types):
            accepted = overload.args[min(index, len(overload.args) - 1)]
            if not _known(given) or ANY in accepted:
                continue
            if "T" in accepted:
                if bound is None:
                    bound = given
                elif bound != given:
                    return False
                continue
            if given not in accepted:
                return False
        if overload.returns == "T":
            return bound or ANY
        return overload.returns

    @staticmethod
    def _signatures(canonical: str) -> str:
        sigs = []
        for sig in FUNCTIONS[canonical]:
            params, _, returns = sig.partition("->")
            sigs.append(f"{canonical}({params.strip().replace('DateTime', 'Date/Time')})")
        return "; it accepts " + " or ".join(sigs)

    def silent_mistakes(self, canonical: str, args: Sequence[tuple], types: List[str]) -> None:
        if canonical == "ToText" and types and types[0] == "WorkDate":
            self.add("FML005", "ToText() does not accept a WorkDate; convert it with ToDate(...) first")
        if canonical == "Count" and any(t == "RecordList" for t in types):
            self.add("FML007", "Count(GetRecords(...)) is always 1, because it counts its one "
                     "argument; use Size(GetRecords(...)) to count records")
        if canonical == "IsNull" and types and types[0] == "Text":
            self.add("FML007", "IsNull() is false for empty text; test text with Trim([x]) = \"\"")
        if canonical == "ToText" and types and types[0] == "Boolean":
            self.add("FML007", "ToText() of a Boolean gives \"1\" or \"0\"; "
                     "use If(x, \"Yes\", \"No\") for words")
        if canonical == "Round" and len(args) == 2 and types[0] == "Number":
            step = args[1]
            if step[0] == "lit" and step[1] == "Number" and step[2].isdigit() and int(step[2]) > 1:
                self.add("FML007", f"Round(x, {step[2]}) rounds to the nearest multiple of {step[2]}, "
                         f"not to {step[2]} decimal places; for 2 places write Round(x, 0.01)")


def check_formula(
    text: str,
    fields: Mapping[str, Optional[str]],
    expected: Optional[str] = None,
) -> List[Finding]:
    try:
        parser = _Parser(tokenize(text))
        tree = parser.program()
    except FormulaSyntaxError as error:
        return [("FML003", str(error))]
    if tree is None:
        return []

    variables: Dict[str, str] = {}
    checker = _Checker(fields, variables)
    for name, declared, value in parser.decls:
        actual = checker.type_of(value)
        if _known(actual) and actual != declared:
            checker.add("FML005", f"the variable '{name}' is declared {_show(declared)} "
                        f"and given a {_show(actual)}")
        variables[name.lower()] = declared
    result = checker.type_of(tree)
    if expected and _known(result) and result != expected:
        checker.add("FML006", f"returns a {_show(result)}, and where it sits it must "
                    f"return a {_show(expected)}")
    return checker.findings


__all__ = ["FormulaSyntaxError", "check_formula", "tokenize"]
