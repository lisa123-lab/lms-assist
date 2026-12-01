import os
PROMPT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")


def load(name: str) -> str:
    with open(os.path.join(PROMPT_DIR, name), encoding="utf-8") as f:
        return f.read()


def fill(template: str, **kw) -> str:
    """Safe placeholder fill (plain replace, so JSON braces in prompts never break)."""
    for k, v in kw.items():
        template = template.replace("{" + k + "}", str(v))
    return template
