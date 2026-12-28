RULES = {
    "division-by-zero": ("Dividing by zero raises ZeroDivisionError and crashes the program.",
                         "The divisor is a constant 0 or is never checked before use."),
    "syntax-error": ("Python cannot parse this file, so none of it can run.",
                     "Invalid syntax such as a missing bracket, colon or quote."),
    "none-comparison": ("Comparing to None with == can give wrong results if a class overrides equality.",
                        "None is a singleton, so identity ('is') is the correct check."),
    "eval-used": ("eval() runs arbitrary code from a string, which is a security risk.",
                  "Dynamic code execution on data that may be untrusted."),
    "exec-used": ("exec() runs arbitrary code from a string, which is a security risk.",
                  "Dynamic code execution on data that may be untrusted."),
    "bare-except": ("A bare 'except:' also catches KeyboardInterrupt and hides real errors.",
                    "The exception type is not specified."),
    "unused-variable": ("A variable is assigned but never used, which often means a logic slip.",
                        "Leftover code or the wrong variable being returned/used."),
    "unused-import": ("An imported module is never used.", "Leftover import."),
    "dangerous-default-value": ("A mutable default argument is shared between calls and keeps old data.",
                                "Default values are created once, when the function is defined."),
    "pointless-statement": ("This statement computes a value and throws it away.",
                            "A missing 'return' or assignment."),
    "undefined-variable": ("A name is used but never defined, so this raises NameError at runtime.",
                           "A typo, a missing import or a missing definition."),
    "unreachable": ("This code can never run.", "It comes after return/raise/break or inside a dead branch."),
}


def rule_explanation(rule: str, description: str):
    if rule in RULES:
        return RULES[rule]
    return (description, "See the analyzer message; the AI analysis adds more detail.")