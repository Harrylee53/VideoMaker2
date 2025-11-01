import sys
import re
from rich.console import Console
from rich.markdown import Markdown
from rich.padding import Padding
from rich.panel import Panel
from rich.columns import Columns
from rich.text import Text
from utils import settings

console = Console()

def _clean_text(text: str) -> str:
    """Helper function to clean emoji shortcodes and Unicode emojis from text."""
    if sys.platform == "win32" or settings.config["settings"]["tts"]["no_emojis"]:
        # Remove emoji shortcodes and Unicode emojis
        text = re.sub(r':\w+:', '', text)
        text = re.sub(
            r'[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F700-\U0001F77F\U0001F780-\U0001F7FF\U0001F800-\U0001F8FF\U0001F900-\U0001F9FF\U0001FA00-\U0001FA6F\U0001FA70-\U0001FAFF\U00002700-\U000027BF\U0001F1E6-\U0001F1FF]+',
            '', text, flags=re.UNICODE
        )
    return text

def _fallback_print(text: str) -> None:
    """Fallback printing for UnicodeEncodeError."""
    fallback_text = text.encode(sys.stdout.encoding, errors='replace').decode(sys.stdout.encoding)
    print(fallback_text.replace("#", "").strip())

def print_markdown(text: str) -> None:
    """Prints a rich info message. Support Markdown syntax."""
    try:
        clean_text = _clean_text(text)
        md = Padding(Markdown(clean_text), 2)
        console.print(md)
    except UnicodeEncodeError:
        _fallback_print(text)

def print_step(text: str) -> None:
    """Prints a rich info message."""
    try:
        clean_text = _clean_text(text)
        panel = Panel(Text(clean_text, justify="left"))
        console.print(panel)
    except UnicodeEncodeError:
        _fallback_print(text)

def print_table(items: list) -> None:
    """Prints items in a table."""
    try:
        clean_items = [_clean_text(item) for item in items]
        console.print(Columns([Panel(f"[yellow]{item}", expand=True) for item in clean_items]))
    except UnicodeEncodeError:
        for item in items:
            _fallback_print(item)

def print_substep(text: str, style: str = "") -> None:
    """Prints a rich colored info message without the panelling."""
    try:
        clean_text = _clean_text(text)
        console.print(clean_text, style=style)
    except UnicodeEncodeError:
        _fallback_print(text)

def handle_input(
    message: str = "",
    check_type=False,
    match: str = "",
    err_message: str = "",
    nmin=None,
    nmax=None,
    oob_error="",
    extra_info="",
    options: list = None,
    default=NotImplemented,
    optional=False,
):
    if optional:
        console.print(message + "\n[green]This is an optional value. Do you want to skip it? (y/n)")
        if input().casefold().startswith("y"):
            return default if default is not NotImplemented else ""
    if default is not NotImplemented:
        console.print(
            "[green]"
            + message
            + '\n[blue bold]The default value is "'
            + str(default)
            + '"\nDo you want to use it?(y/n)'
        )
        if input().casefold().startswith("y"):
            return default
    if options is None:
        match = re.compile(match)
        console.print("[green bold]" + extra_info, no_wrap=True)
        while True:
            console.print(message, end="")
            user_input = input("").strip()
            if check_type is not False:
                try:
                    user_input = check_type(user_input)
                    if (nmin is not None and user_input < nmin) or (
                        nmax is not None and user_input > nmax
                    ):
                        # FAILSTATE Input out of bounds
                        console.print("[red]" + oob_error)
                        continue
                    break  # Successful type conversion and number in bounds
                except ValueError:
                    # Type conversion failed
                    console.print("[red]" + err_message)
                    continue
            elif match != "" and re.match(match, user_input) is None:
                console.print("[red]" + err_message + "\nAre you absolutely sure it's correct?(y/n)")
                if input().casefold().startswith("y"):
                    break
                continue
            else:
                # FAILSTATE Input STRING out of bounds
                if (nmin is not None and len(user_input) < nmin) or (
                    nmax is not None and len(user_input) > nmax
                ):
                    console.print("[red bold]" + oob_error)
                    continue
                break  # SUCCESS Input STRING in bounds
        return user_input
    console.print(extra_info, no_wrap=True)
    while True:
        console.print(message, end="")
        user_input = input("").strip()
        if check_type is not False:
            try:
                isinstance(eval(user_input), check_type)
                return check_type(user_input)
            except:
                console.print(
                    "[red bold]"
                    + err_message
                    + "\nValid options are: "
                    + ", ".join(map(str, options))
                    + "."
                )
                continue
        if user_input in options:
            return user_input
        console.print(
            "[red bold]" + err_message + "\nValid options are: " + ", ".join(map(str, options)) + "."
        )
