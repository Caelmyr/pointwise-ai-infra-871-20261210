from math import isfinite

from .encoding import array, integer, object_value, text


def strings(value, name, upper):
    return tuple(text(item, name, upper) for item in array(value, name))


def number(value, name, lower=None, upper=None):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f"{name} must be finite")
    if lower is not None and value < lower:
        raise ValueError(f"{name} is below {lower}")
    if upper is not None and value > upper:
        raise ValueError(f"{name} is above {upper}")
    return value


def counts(value, name, lower, upper):
    return tuple(sorted((text(key, "term", 128), integer(count, key, lower, upper))
                        for key, count in object_value(value, name).items()))


def flag(value, name):
    if type(value) is not bool:
        raise ValueError(f"{name} must be Boolean")
    return value


def validate(value, name, kind, limits):
    validators = {"text": text, "integer": integer, "number": number,
                  "strings": strings, "counts": counts, "flag": flag,
                  "object": object_value, "array": array}
    return validators[kind](value, name, *limits)


def external(value, kind):
    if kind == "counts":
        return dict(value)
    if kind in ("array", "strings"):
        return list(value)
    return value


def project(records, names):
    for name in names:
        if not isinstance(name, str):
            raise ValueError("projection fields must be strings")
    return [{name: item[name] for name in names if name in item} for item in records]


def limits_of(fields, requested):
    result = []
    for name in requested:
        if name not in fields:
            raise ValueError(f"unrecognized field {name}")
        result.append(name)
    return result


def select_rows(rows, criteria, columns):
    for key in criteria:
        if key not in columns:
            raise ValueError(f"unrecognized filter field {key}")
    return tuple(row for row in rows if all(row.get(key) == value for key, value in criteria.items()))
