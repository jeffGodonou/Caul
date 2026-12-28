"""Safe evaluation and unit conversion for spoken calculations."""

import ast
import math
import operator
import re
import unicodedata


_FUNCTIONS = {
    name: getattr(math, name)
    for name in (
        "sqrt", "sin", "cos", "tan", "asin", "acos", "atan",
        "log", "log10", "log2", "radians", "degrees",
    )
}
_FUNCTIONS.update({"ln": math.log})
_UNIT_GROUPS = {
    "length": {
        "m": 1,
        "km": 1000,
        "cm": 0.01,
        "mm": 0.001,
        "mi": 1609.344,
        "ft": 0.3048,
        "in": 0.0254,
    },
    "mass": {
        "kg": 1,
        "g": 0.001,
        "mg": 0.000001,
        "lb": 0.45359237,
        "oz": 0.028349523125,
    },
    "volume": {"l": 1, "ml": 0.001, "gal": 3.785411784},
    "time": {"s": 1, "min": 60, "h": 3600, "day": 86400},
}
_UNIT_ALIASES = {
    "meter": "m", "meters": "m", "metre": "m", "metres": "m",
    "kilometer": "km", "kilometers": "km", "kilometre": "km",
    "kilometres": "km", "centimeter": "cm", "centimeters": "cm",
    "centimetre": "cm", "centimetres": "cm", "millimeter": "mm",
    "millimeters": "mm", "millimetre": "mm", "millimetres": "mm",
    "mile": "mi", "miles": "mi", "foot": "ft", "feet": "ft",
    "inch": "in", "inches": "in", "pound": "lb", "pounds": "lb",
    "lbs": "lb", "gram": "g", "grams": "g", "kilogram": "kg",
    "kilograms": "kg", "milligram": "mg", "milligrams": "mg",
    "ounce": "oz", "ounces": "oz", "liter": "l", "liters": "l",
    "litre": "l", "litres": "l", "milliliter": "ml",
    "milliliters": "ml", "millilitre": "ml", "millilitres": "ml",
    "gallon": "gal", "gallons": "gal", "second": "s", "seconds": "s",
    "sec": "s", "minute": "min", "minutes": "min", "hour": "h",
    "hours": "h", "hr": "h", "day": "day", "days": "day",
    "c": "celsius", "celsius": "celsius", "fahrenheit": "fahrenheit",
    "f": "fahrenheit",
}
_WORD_OPERATORS = {
    "plus", "minus", "moins", "times", "fois", "divided",
    "multiplied", "divise", "multiplie", "puissance",
}


def _ascii(text):
    # Remove accents for consistent English/French expression matching while
    # preserving the original characters outside this normalization path.
    return "".join(
        character
        for character in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(character)
    )


def _replace_spoken_numbers(expression):
    from caul_calendar import _spoken_number

    # Tokenize words separately from whitespace and symbols so the longest
    # recognized spoken number can be replaced before operator normalization.
    tokens = re.findall(r"[a-zA-ZÀ-ÿ]+|\s+|.", expression)
    result = []
    index = 0
    while index < len(tokens):
        if not tokens[index][:1].isalpha():
            result.append(tokens[index])
            index += 1
            continue
        if tokens[index] in _WORD_OPERATORS:
            result.append(tokens[index])
            index += 1
            continue

        words = []
        end = index
        while end < len(tokens):
            if tokens[end].isspace():
                if end + 1 < len(tokens) and tokens[end + 1][:1].isalpha():
                    words.append(tokens[end])
                    end += 1
                    continue
                break
            if tokens[end][:1].isalpha() and tokens[end] not in _WORD_OPERATORS:
                words.append(tokens[end])
                end += 1
                continue
            break

        converted = False
        previous_word = next(
            (token for token in reversed(tokens[:index]) if token.strip()), ""
        )
        if tokens[index] == "cent" and previous_word == "pour":
            result.append(tokens[index])
            index += 1
            continue
        for count in range(len(words), 0, -1):
            phrase = "".join(words[:count]).strip()
            number = _spoken_number(phrase)
            if number is not None:
                result.append(str(number))
                index += max(
                    position + 1
                    for position, token in enumerate(words[:count])
                    if token[:1].isalpha()
                )
                converted = True
                break
        if not converted:
            result.append(tokens[index])
            index += 1
    return "".join(result)


def _convert_units(expression):
    # Unit conversions run before general expression parsing so aliases and
    # temperature formulas can be handled explicitly.
    text = _ascii(expression.lower()).replace("°", " ")
    text = re.sub(r"\bdegrees?\s+(celsius|fahrenheit)\b", r"\1", text)
    text = re.sub(r"\bdegres?\s+(celsius|fahrenheit)\b", r"\1", text)
    text = re.sub(r"^(?:convert|convertir|convertis)\s+", "", text)
    match = re.fullmatch(
        r"\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))\s+([a-z]+)"
        r"\s+(?:to|into|en|vers)\s+([a-z]+)\s*",
        text,
    )
    if not match:
        return None

    value = float(match.group(1))
    source = _UNIT_ALIASES.get(match.group(2), match.group(2))
    target = _UNIT_ALIASES.get(match.group(3), match.group(3))
    if source in {"celsius", "fahrenheit"} and target in {"celsius", "fahrenheit"}:
        if source == target:
            return value
        if source == "celsius":
            return value * 9 / 5 + 32
        return (value - 32) * 5 / 9

    for units in _UNIT_GROUPS.values():
        if source in units and target in units:
            return value * units[source] / units[target]
    return None


def _normalize_expression(expression):
    # Convert spoken English and French forms into Python expression syntax.
    expression = _ascii(expression.lower().strip())
    expression = re.sub(
        r"\b(?:racine carree de|square root(?: of)?)\s*([\d.]+)",
        r"sqrt(\1)",
        expression,
    )
    expression = re.sub(
        r"\b(?:sinus de|sine? of)\s*([\d.]+)", r"sin(\1)", expression
    )
    expression = re.sub(
        r"\b(?:cosinus de|cosine? of)\s*([\d.]+)", r"cos(\1)", expression
    )
    expression = re.sub(
        r"\b(?:tangente de|tangent of)\s*([\d.]+)", r"tan(\1)", expression
    )
    expression = re.sub(
        r"\b(?:logarithme naturel de|natural log of)\s*([\d.]+)",
        r"ln(\1)",
        expression,
    )
    expression = re.sub(
        r"\b(?:logarithme de|logarithm of)\s*([\d.]+)",
        r"log10(\1)",
        expression,
    )
    expression = re.sub(r"\b(?:un demi|une moitie|one half)\b", "1/2", expression)
    expression = re.sub(r"\b(?:un tiers|one third)\b", "1/3", expression)
    expression = re.sub(r"\b(?:un quart|one quarter)\b", "1/4", expression)
    expression = _replace_spoken_numbers(expression)
    expression = re.sub(r"\b(\d+)\s+(?:demi|demis|half)\b", r"(\1/2)", expression)
    expression = re.sub(r"\b(\d+)\s+tiers?\b", r"(\1/3)", expression)
    expression = re.sub(r"\b(\d+)\s+quarts?\b", r"(\1/4)", expression)

    percent_of = re.fullmatch(
        r"\s*([-+]?\d+(?:\.\d+)?)\s*(?:%|percent|per cent|pour cent)"
        r"\s*(?:of|de)\s*([-+]?\d+(?:\.\d+)?)\s*",
        expression,
    )
    if percent_of:
        return "({}/100)*({})".format(percent_of.group(1), percent_of.group(2))
    percentage = re.fullmatch(
        r"\s*([-+]?\d+(?:\.\d+)?)\s*(?:%|percent|per cent|pour cent)\s*",
        expression,
    )
    if percentage:
        return "({}/100)".format(percentage.group(1))

    for phrase, symbol in (
        ("to the power of", "**"),
        ("divided by", "/"),
        ("multiplied by", "*"),
        ("times", "*"),
        ("plus", "+"),
        ("minus", "-"),
        ("fois", "*"),
        ("divise par", "/"),
        ("multiplie par", "*"),
        ("puissance(?: de)?", "**"),
    ):
        expression = re.sub(r"\b{}\b".format(phrase), symbol, expression)
    expression = re.sub(r"\b(?:au carre|squared)\b", "**2", expression)
    expression = re.sub(r"\bpercent(?:age)?\s+of\b", "/100 *", expression)
    return expression


def calculate(expression):
    """Evaluate safe arithmetic, scientific functions, percentages, and unit conversions."""
    expression = _ascii(str(expression).lower().strip())
    expression = re.sub(r"\b(?:un demi|une moitie|one half)\b", "1/2", expression)
    expression = re.sub(r"\b(?:un tiers|one third)\b", "1/3", expression)
    expression = re.sub(r"\b(?:un quart|one quarter)\b", "1/4", expression)
    expression = _replace_spoken_numbers(expression)
    converted = _convert_units(expression)
    if converted is not None:
        if not math.isfinite(converted):
            raise ValueError("The result is not a finite number.")
        return converted

    expression = _normalize_expression(expression)
    # Parse the expression, then evaluate only the explicitly allowed AST nodes;
    # this prevents attribute access, arbitrary calls, and other code execution.
    tree = ast.parse(expression, mode="eval")
    operations = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
    }

    def evaluate(node):
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = evaluate(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            left = evaluate(node.left)
            right = evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("The exponent is too large.")
            return operations[type(node.op)](left, right)
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in _FUNCTIONS
            and len(node.args) in (1, 2)
            and not node.keywords
        ):
            function = _FUNCTIONS[node.func.id]
            if len(node.args) == 2 and node.func.id in {"log"}:
                return function(evaluate(node.args[0]), evaluate(node.args[1]))
            if len(node.args) == 1:
                return function(evaluate(node.args[0]))
        raise ValueError("Only supported arithmetic and scientific functions are allowed.")

    try:
        result = evaluate(tree)
        finite = math.isfinite(result)
    except OverflowError as error:
        raise ValueError("The result is outside the supported range.") from error
    if not isinstance(result, (int, float)) or not finite:
        raise ValueError("The result is not a finite number.")
    return result


def _format_number(value):
    return str(int(value)) if value == int(value) else str(value)
