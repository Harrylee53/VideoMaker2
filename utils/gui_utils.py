import json
import re
from pathlib import Path

import toml
import tomlkit
from flask import flash


def safe_type_convert(type_name: str, value: str):
    if type_name == "int":
        return int(value)
    elif type_name == "str":
        return str(value)
    elif type_name == "bool":
        return True if value in ("True", "true", "1") else False
    elif type_name == "float":
        return float(value)
    else:
        raise ValueError(f"Unknown type: {type_name}")


# Get validation checks from template
def get_checks():
    template = toml.load("utils/.config.template.toml")
    checks = {}

    def unpack_checks(obj: dict):
        for key in obj.keys():
            if "optional" in obj[key].keys():
                checks[key] = obj[key]
            else:
                unpack_checks(obj[key])

    unpack_checks(template)

    return checks


# Get current config (from config.toml) as dict
def get_config(obj: dict, done={}):
    for key in obj.keys():
        if not isinstance(obj[key], dict):
            done[key] = obj[key]
        else:
            get_config(obj[key], done)

    return done


# Checks if value is valid
def check(value, checks):
    incorrect = False

    if value == "False":
        value = ""

    if not incorrect and "type" in checks:
        try:
            value = safe_type_convert(checks["type"], value)
        except Exception:
            incorrect = True

    if (
        not incorrect and "options" in checks and value not in checks["options"]
    ):  # FAILSTATE Value is not one of the options
        incorrect = True
    if (
        not incorrect
        and "regex" in checks
        and (
            (isinstance(value, str) and re.match(checks["regex"], value) is None)
            or not isinstance(value, str)
        )
    ):  # FAILSTATE Value doesn't match regex, or has regex but is not a string.
        incorrect = True

    if (
        not incorrect
        and not hasattr(value, "__iter__")
        and (
            ("nmin" in checks and checks["nmin"] is not None and value < checks["nmin"])
            or ("nmax" in checks and checks["nmax"] is not None and value > checks["nmax"])
        )
    ):
        incorrect = True

    if (
        not incorrect
        and hasattr(value, "__iter__")
        and (
            ("nmin" in checks and checks["nmin"] is not None and len(value) < checks["nmin"])
            or ("nmax" in checks and checks["nmax"] is not None and len(value) > checks["nmax"])
        )
    ):
        incorrect = True

    if incorrect:
        return "Error"

    return value


# Modify settings (after form is submitted)
def modify_settings(data: dict, config_load, checks: dict):
    # Modify config settings
    def modify_config(obj: dict, name: str, value: any):
        for key in obj.keys():
            if name == key:
                obj[key] = value
            elif not isinstance(obj[key], dict):
                continue
            else:
                modify_config(obj[key], name, value)

    # Remove empty/incorrect key-value pairs
    data = {key: value for key, value in data.items() if value and key in checks.keys()}

    # Validate values
    for name in data.keys():
        value = check(data[name], checks[name])

        # Value is invalid
        if value == "Error":
            flash("Some values were incorrect and didn't save!", "error")
        else:
            # Value is valid
            modify_config(config_load, name, value)

    # Save changes in config.toml
    with Path("config.toml").open("w") as toml_file:
        toml_file.write(tomlkit.dumps(config_load))

    flash("Settings saved!")

    return get_config(config_load)


# Delete background video
def delete_background(key):
    backgrounds_path = Path("utils/backgrounds.json")
    try:
        with backgrounds_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        flash("Backgrounds file is missing or corrupted.", "error")
        return

    if data.pop(key, None) is None:
        flash("Couldn't find this background. Try refreshing the page.", "error")
        return

    with backgrounds_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    # Remove background video from ".config.template.toml"
    config_template_path = Path("utils/.config.template.toml")
    config = tomlkit.loads(config_template_path.read_text())
    try:
        config["settings"]["background"]["background_choice"]["options"].remove(key)
    except ValueError:
        # Key not in list, can happen if files are out of sync.
        # Silently ignore to prevent a crash.
        pass
    with config_template_path.open("w") as toml_file:
        toml_file.write(tomlkit.dumps(config))

    flash(f'Successfully removed "{key}" background!')


# Add background video
def add_background(youtube_uri, filename, citation, position):
    # Validate YouTube URI
    yt_regex = re.compile(r"(?:\/|%3D|v=|vi=)([0-9A-z\-_]{11})(?:[%#?&]|$)").search(youtube_uri)
    if not yt_regex:
        flash("YouTube URI is invalid!", "error")
        return
    youtube_uri = f"https://www.youtube.com/watch?v={yt_regex.group(1)}"

    # Check if position is valid
    if position == "" or position == "center":
        position = "center"
    elif position.isdecimal():
        position = int(position)
    else:
        flash('Position is invalid! It can be "center" or a decimal number.', "error")
        return

    # Sanitize filename
    filename_regex = re.compile(r"^[a-zA-Z0-9\s_-]{1,100}$").match(filename)
    if not filename_regex:
        flash("Filename is invalid!", "error")
        return
    filename = filename.replace(" ", "_")

    # Read, check, and update backgrounds.json
    backgrounds_path = Path("utils/backgrounds.json")
    try:
        with backgrounds_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}

    # Check for duplicates
    if filename in data:
        flash("Background video with this name already exists!", "error")
        return
    if any(v[0] == youtube_uri for v in data.values()):
        flash("Background video with this YouTube URI is already added!", "error")
        return

    # Add new background and write to file
    data[filename] = [youtube_uri, filename + ".mp4", citation, position]
    with backgrounds_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

    # Add background video to ".config.template.toml"
    config_template_path = Path("utils/.config.template.toml")
    config = tomlkit.loads(config_template_path.read_text())
    config["settings"]["background"]["background_choice"]["options"].append(filename)
    with config_template_path.open("w") as toml_file:
        toml_file.write(tomlkit.dumps(config))

    flash(f'Added "{citation}-{filename}.mp4" as a new background video!')
