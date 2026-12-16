#=============================================================================
# Course: CS-31 Python Programming
# Project: Extend Character Generator + Battle Simulator
# Student: Carlos Farias
# Date 12/15/2026
#============================================================================ 

"""
Realm of Champions - Character Manager & Battle Arena
=====================================================
A menu-driven RPG tool built on top of the Random Character Generator.

Features
  1. Create random characters (saved permanently in characters.csv)
  2. List every character in a table
  3. Search a character by name (full stats + win/loss history)
  4. Delete a character (with an "ARE YOU SURE?" safeguard)
  5. Battle arena: pick the fighters or let fate decide, then fight
     turn-by-turn yourself (attack / heavy strike / heal / defend / flee)
     or watch an automatic battle
  6. Leaderboard
  7. Exit

Every change is written to characters.csv immediately, so nothing is lost
between sessions.

How the program is organised (built and tested one piece at a time):
  Stage 1 - Constants, input validation, CSV storage, character creation
  Stage 2 - Display, create / list / search / delete menu actions
  Stage 3 - Battle engine, growth after battles, history recording
  Stage 4 - Seed data, main menu, program entry point
"""

import csv
import os
import random
import re       # (regular expressions): validating character names If it fails, the player sees the "Names must be 2-20 characters..." message and is asked again.
import shutil   #backing up a damaged CSV
import time
from datetime import date

# ===========================================================================
# STAGE 1 - CONSTANTS
# ===========================================================================

# Folder where characters.csv is stored.
# Set CUSTOM_FOLDER with Github path, or set it to "" to use the script's folder.
CUSTOM_FOLDER = r"\workspaces\-python-class-26-BetobeberCS31\projects\final"

if CUSTOM_FOLDER:
    DATA_FOLDER = CUSTOM_FOLDER
else:
    try:
        DATA_FOLDER = os.path.dirname(os.path.abspath(__file__))
    except NameError:                  # __file__ doesn't exist in some editors/shells
        DATA_FOLDER = os.getcwd()      # fall back to the current working folder

try:
    os.makedirs(DATA_FOLDER, exist_ok=True)   # create the folder if it's missing
except OSError:
    pass

DATA_FILE = os.path.join(DATA_FOLDER, "characters.csv")

# Pause length multiplier. 1.0 = one second per action. (Handy for testing:
# set the environment variable CHARACTER_GAME_DELAY=0 to skip the waiting.)
try:
    DELAY_SCALE = float(os.environ.get("CHARACTER_GAME_DELAY", "1.0"))
except ValueError:
    DELAY_SCALE = 1.0

# When True, narrate() prints nothing and never waits (used to seed history).
QUIET = False

RACES = ["Human", "Elf", "Dwarf", "Half-Orc", "Halfling"]
CLASSES = ["Warrior", "Wizard", "Rogue", "Cleric", "Ranger"]

# Each class has its own flavour text when it attacks.
ATTACK_VERBS = {
    "Warrior": "slashes at",
    "Wizard": "hurls a fireball at",
    "Rogue": "stabs from the shadows at",
    "Cleric": "smites",
    "Ranger": "looses an arrow at",
}

# Names offered when the player leaves the name blank.
HERO_NAMES = [
    "Aria Stormblade", "Brakka Ironfist", "Cinder", "Dorian Vale",
    "Elowen", "Fenwick Quickfoot", "Grunt", "Hexa the Wise",
    "Ivor Darkwood", "Juniper", "Kael Brightshield", "Lyra Nightwind",
    "Morgrim", "Nessa Swiftfoot", "Orin the Bold", "Pip Thistledown",
]

STAT_KEYS = ["strength", "wisdom", "dexterity", "charisma", "constitution"]
STAT_CAP = 30          # No stat may grow past this value
HISTORY_LIMIT = 50     # Keep only the most recent battles in the CSV

# Column order of the CSV file.
CSV_FIELDS = (
    ["name", "race", "class", "level", "xp", "max_hp"]
    + STAT_KEYS
    + ["wins", "losses", "battles", "damage_dealt", "damage_taken",
       "healing_done", "history"]
)
# Columns that must be whole numbers.
INT_FIELDS = (
    ["level", "xp", "max_hp"] + STAT_KEYS
    + ["wins", "losses", "battles", "damage_dealt", "damage_taken", "healing_done"]
)


# ===========================================================================
# STAGE 1 - SCREEN HELPERS
# ===========================================================================

def narrate(text, seconds=1.0):
    """Print one line of battle narration, then pause so the player can read it."""
    if QUIET:
        return
    print(text)
    time.sleep(seconds * DELAY_SCALE)


def print_header(title):
    """Print a boxed section title."""
    line = "=" * 60
    print(f"\n{line}\n{title.center(60)}\n{line}")


# ===========================================================================
# STAGE 1 - INPUT VALIDATION
# ===========================================================================

def ask_yes_no(question):
    """Keep asking until the player answers y or n. Returns True for yes."""
    while True:
        answer = input(f"{question} (y/n): ").strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("  Please type 'y' or 'n'.")


def ask_choice(prompt, valid_options):
    """Ask until the answer is one of valid_options (case-insensitive)."""
    valid = [str(v).lower() for v in valid_options]
    while True:
        answer = input(prompt).strip().lower()
        if answer in valid:
            return answer
        print(f"  Invalid choice. Please enter one of: {', '.join(valid)}")


def ask_number(prompt, low, high):
    """Ask for a whole number between low and high (inclusive)."""
    while True:
        answer = input(prompt).strip()
        try:
            number = int(answer)
        except ValueError:
            print(f"  '{answer}' is not a number. Enter a number from {low} to {high}.")
            continue
        if low <= number <= high:
            return number
        print(f"  Out of range. Enter a number from {low} to {high}.")


# Names: 2-20 characters, letters/digits/spaces and a few punctuation marks.
# (Characters like | and ; are blocked because they are used in the history field.)
NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 '.\-]{1,19}$")


def name_is_taken(name, characters):
    """True if a character with this name already exists (ignoring case)."""
    return any(c["name"].lower() == name.lower() for c in characters)


def ask_character_name(characters):
    """
    Ask for a character name. Returns the valid, unused name,
    or None if the player pressed Enter (meaning: pick a random name).
    """
    while True:
        name = input("Name your character (or press Enter for a random name): ").strip()
        name = " ".join(name.split())          # tidy up repeated spaces
        if name == "":
            return None
        if not NAME_PATTERN.match(name):
            print("  Names must be 2-20 characters: letters, numbers, spaces, ' . -")
        elif name_is_taken(name, characters):
            print(f"  A character named '{name}' already exists. Pick another name.")
        else:
            return name


def pick_random_name(characters):
    """Choose an unused name from HERO_NAMES (adds a number if all are used)."""
    unused = [n for n in HERO_NAMES if not name_is_taken(n, characters)]
    if unused:
        return random.choice(unused)
    number = 2
    while True:
        candidate = f"{random.choice(HERO_NAMES)} {number}"[:20]
        if not name_is_taken(candidate, characters):
            return candidate
        number += 1


# ===========================================================================
# STAGE 1 - CHARACTER CREATION
# ===========================================================================

def roll_race():
    """Roll a 1-100 die and use if/elif/else to choose a race."""
    roll = random.randint(1, 100)
    if roll <= 30:
        return "Human"        # 30%
    elif roll <= 50:
        return "Elf"          # 20%
    elif roll <= 70:
        return "Dwarf"        # 20%
    elif roll <= 85:
        return "Half-Orc"     # 15%
    else:
        return "Halfling"     # 15%


def apply_race_bonus(character):
    """Each race is naturally gifted in something."""
    race = character["race"]
    if race == "Human":
        for key in STAT_KEYS:             # Versatile: +1 to everything
            character[key] += 1
    elif race == "Elf":
        character["dexterity"] += 3       # Graceful
    elif race == "Dwarf":
        character["constitution"] += 3    # Tough
    elif race == "Half-Orc":
        character["strength"] += 3        # Mighty
    else:                                 # Halfling: lucky and charming
        character["charisma"] += 2
        character["dexterity"] += 1


def create_character(name):
    """Build a brand-new character with random race, class and stats."""
    character = {
        "name": name,
        "race": roll_race(),
        "class": random.choice(CLASSES),
        "level": 1,
        "xp": 0,
    }
    for key in STAT_KEYS:
        character[key] = random.randint(3, 15)
    apply_race_bonus(character)

    # Hit points: random base plus Constitution
    character["max_hp"] = random.randint(20, 30) + character["constitution"]

    # Fresh battle record
    character.update({"wins": 0, "losses": 0, "battles": 0,
                      "damage_dealt": 0, "damage_taken": 0,
                      "healing_done": 0, "history": ""})
    return character


# ===========================================================================
# STAGE 1 - HISTORY HELPERS
# History is stored in one CSV cell as entries separated by ';', each entry
# being  date|RESULT|opponent|rounds|how-it-ended
# ===========================================================================

def get_history(character):
    """Return the battle history as a list of dicts (oldest first)."""
    entries = []
    for chunk in character["history"].split(";"):
        parts = chunk.split("|")
        if len(parts) == 5:
            entries.append({"date": parts[0], "result": parts[1],
                            "opponent": parts[2], "rounds": parts[3],
                            "how": parts[4]})
    return entries


def add_history(character, result, opponent, rounds, how):
    """Append one battle to the character's history (keeps the latest 50)."""
    entry = f"{date.today().isoformat()}|{result}|{opponent}|{rounds}|{how}"
    chunks = [c for c in character["history"].split(";") if c]
    chunks.append(entry)
    character["history"] = ";".join(chunks[-HISTORY_LIMIT:])


# ===========================================================================
# STAGE 1 - CSV STORAGE
# ===========================================================================

def row_to_character(row):
    """Convert one CSV row (all text) into a character dict. Raises on bad data."""
    character = {
        "name": row["name"].strip(),
        "race": row["race"].strip(),
        "class": row["class"].strip(),
        "history": row.get("history") or "",
    }
    if not character["name"]:
        raise ValueError("missing name")
    for field in INT_FIELDS:
        character[field] = int(row[field])
    return character


def load_characters():
    """
    Read characters.csv. Returns a list of characters, or None if the file
    does not exist yet (so the caller can create the starter roster).
    """
    if not os.path.exists(DATA_FILE):
        return None
    characters = []
    skipped = 0
    try:
        with open(DATA_FILE, newline="", encoding="utf-8") as file:
            for line_number, row in enumerate(csv.DictReader(file), start=2):
                try:
                    characters.append(row_to_character(row))
                except (ValueError, KeyError, TypeError, AttributeError):
                    skipped += 1
                    print(f"  (Skipped a damaged row on line {line_number} of the CSV file.)")
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        print(f"  Could not read {DATA_FILE}: {error}")
        return []
    if skipped:
        # The next save would overwrite the damaged rows, so keep a copy first.
        try:
            shutil.copy(DATA_FILE, DATA_FILE + ".bak")
            print(f"  A backup of the original file was saved as {os.path.basename(DATA_FILE)}.bak")
        except OSError:
            pass
    return characters


def save_characters(characters):
    """
    Write every character to characters.csv. Writes to a temporary file first
    and then swaps it in, so a crash mid-save can never corrupt the data.
    Returns True on success.
    """
    temp_path = DATA_FILE + ".tmp"
    try:
        with open(temp_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for character in characters:
                writer.writerow({field: character[field] for field in CSV_FIELDS})
        os.replace(temp_path, DATA_FILE)
        return True
    except OSError as error:
        print(f"  WARNING: could not save your characters: {error}")
        return False


# ===========================================================================
# STAGE 2 - DISPLAY FUNCTIONS
# ===========================================================================

def win_rate_text(character):
    """Return the win percentage as text, e.g. '62%' (or '--' with no battles)."""
    if character["battles"] == 0:
        return "--"
    return f"{round(100 * character['wins'] / character['battles'])}%"


def health_bar(current, maximum, width=20):
    """Return a text health bar such as [#########-----------] 22/50."""
    filled = 0 if maximum <= 0 else round(width * max(current, 0) / maximum)
    return f"[{'#' * filled}{'-' * (width - filled)}] {max(current, 0)}/{maximum}"


def print_roster_table(characters, numbered=True):
    """Show characters in an aligned table."""
    prefix = " #  " if numbered else ""
    header = (f"{prefix}{'Name':<20} {'Race':<9} {'Class':<8} {'Lv':>2} {'HP':>3}  "
              f"{'STR':>3} {'WIS':>3} {'DEX':>3} {'CHA':>3} {'CON':>3}   {'W-L':>7}")
    print(header)
    print("-" * len(header))
    for index, c in enumerate(characters, start=1):
        number = f"{index:>2}. " if numbered else ""
        record = f"{c['wins']}-{c['losses']}"
        print(f"{number}{c['name']:<20} {c['race']:<9} {c['class']:<8} {c['level']:>2} "
              f"{c['max_hp']:>3}  {c['strength']:>3} {c['wisdom']:>3} {c['dexterity']:>3} "
              f"{c['charisma']:>3} {c['constitution']:>3}   {record:>7}")


def print_character_sheet(character):
    """Show one character's full sheet: traits and battle record."""
    c = character
    print("\n~*~*~*~*~*~*~ CHARACTER SHEET ~*~*~*~*~*~*~")
    print(f"  Name:   {c['name']}")
    print(f"  Race:   {c['race']}")
    print(f"  Class:  {c['class']}")
    print(f"  Level:  {c['level']}   (XP: {c['xp']}, next level at {c['level'] * 5})")
    print(f"  HP:     {c['max_hp']}")
    print("  ---- Traits ----")
    for key in STAT_KEYS:
        value = c[key]
        print(f"  {key.capitalize():<13}{value:>3}  {'*' * (value * 20 // STAT_CAP)}")
    print("  ---- Battle Record ----")
    print(f"  Battles: {c['battles']}   Wins: {c['wins']}   Losses: {c['losses']}   "
          f"Win rate: {win_rate_text(c)}")
    print(f"  Damage dealt: {c['damage_dealt']}   Damage taken: {c['damage_taken']}   "
          f"Health healed: {c['healing_done']}")
    history = get_history(c)
    if not history:
        print("  Battle history: no battles yet.")
    else:
        print("  ---- Recent History (newest first) ----")
        for entry in reversed(history[-10:]):
            tag = "WIN " if entry["result"] == "WIN" else "LOSS"
            print(f"  {entry['date']}  {tag}  vs {entry['opponent']} "
                  f"({entry['rounds']} rounds, {entry['how']})")
    print("~" * 45)


# ===========================================================================
# STAGE 2 - SELECTING CHARACTERS
# ===========================================================================

def choose_from_list(characters, prompt):
    """Show a numbered table and return the character the player picks."""
    print_roster_table(characters)
    number = ask_number(f"{prompt} (1-{len(characters)}): ", 1, len(characters))
    return characters[number - 1]


def find_character_by_name(characters):
    """
    Ask for (part of) a name and return the matching character, or None.
    An exact match wins; several partial matches let the player choose.
    """
    query = input("Enter the character's name (or part of it): ").strip().lower()
    if query == "":
        print("  Nothing entered.")
        return None
    for c in characters:                       # exact match first
        if c["name"].lower() == query:
            return c
    matches = [c for c in characters if query in c["name"].lower()]
    if not matches:
        print(f"  No character found matching '{query}'.")
        return None
    if len(matches) == 1:
        return matches[0]
    print(f"  {len(matches)} characters match:")
    return choose_from_list(matches, "Which one do you mean?")


# ===========================================================================
# STAGE 2 - MENU ACTIONS: CREATE / LIST / SEARCH / DELETE
# ===========================================================================

def menu_create_character(characters):
    """Menu option 1: roll a random character; keep it, reroll, or cancel."""
    print_header("CREATE A NEW CHARACTER")
    name = ask_character_name(characters)
    if name is None:
        name = pick_random_name(characters)
        print(f"  The fates have named you... {name}!")

    while True:
        character = create_character(name)
        print_character_sheet(character)
        print("  [K] Keep this character   [R] Reroll the stats   [C] Cancel")
        choice = ask_choice("  Your choice: ", ["k", "r", "c"])
        if choice == "k":
            characters.append(character)
            if save_characters(characters):
                print(f"\n  {name} has joined the realm and was saved to the roster!")
            return
        if choice == "c":
            print("  Character discarded.")
            return
        print("  Rolling the dice again...")


def menu_list_characters(characters):
    """Menu option 2: display every character in a table."""
    print_header("ALL CHARACTERS")
    if not characters:
        print("  The roster is empty. Create a character first!")
        return
    print_roster_table(characters)
    print(f"\n  Total characters: {len(characters)}")


def menu_search_character(characters):
    """Menu option 3: find a character by name and show their full sheet."""
    print_header("SEARCH FOR A CHARACTER")
    if not characters:
        print("  The roster is empty. Create a character first!")
        return
    character = find_character_by_name(characters)
    if character is not None:
        print_character_sheet(character)


def menu_delete_character(characters):
    """Menu option 4: delete a character and all their stats after confirming."""
    print_header("DELETE A CHARACTER")
    if not characters:
        print("  The roster is empty. Nothing to delete.")
        return
    character = choose_from_list(characters, "Which character should be deleted?")
    print_character_sheet(character)
    print(f"  This will permanently erase {character['name']} and ALL of their stats.")
    answer = input("  ARE YOU SURE? Type YES to delete, anything else to cancel: ").strip().lower()
    if answer == "yes":
        characters.remove(character)
        if save_characters(characters):
            print(f"  {character['name']} has been deleted.")
    else:
        print("  Deletion cancelled. Phew!")


# ===========================================================================
# STAGE 3 - BATTLE ENGINE
# A "fighter" is a temporary wrapper around a character that tracks the
# things that only matter during one fight (current HP, potions, etc.).
# ===========================================================================

POTIONS_PER_BATTLE = 3


def show(text=""):
    """Print text immediately (no pause), unless QUIET mode is on."""
    if not QUIET:
        print(text)


def make_fighter(character):
    """Prepare a character for battle: full health and a fresh set of potions."""
    return {
        "char": character,
        "hp": character["max_hp"],
        "start_hp": character["max_hp"],   # remembered for the results screen
        "heals_left": POTIONS_PER_BATTLE,
        "defending": False,    # True after choosing Defend, until their next turn
        "fled": False,         # True if they ran away
        "dealt": 0,            # damage dealt this battle
        "taken": 0,            # damage taken this battle
        "healed": 0,           # hit points restored this battle
    }


def flee_chance(fighter):
    """Percent chance to escape: faster (higher Dexterity) characters flee easier."""
    return min(90, 30 + fighter["char"]["dexterity"] * 2)


# ---------------------------------------------------------------------------
# The four things a fighter can do on their turn (plus fleeing)
# ---------------------------------------------------------------------------

def do_attack(attacker, defender, heavy=False):
    """
    Attack once. Damage comes from Strength (plus a random roll); Dexterity
    gives critical hits and dodging; Charisma adds a rallying-cry bonus;
    Constitution soaks up damage.
    """
    a, d = attacker["char"], defender["char"]
    if heavy:
        narrate(f"  {a['name']} winds up a HEAVY STRIKE against {d['name']}!")
    else:
        verb = ATTACK_VERBS.get(a["class"], "attacks")
        narrate(f"  {a['name']} {verb} {d['name']}!")

    # Can the defender dodge? (Heavy strikes are slow, so easier to dodge.)
    dodge_chance = min(35, d["dexterity"]) + (20 if heavy else 0)
    if random.randint(1, 100) <= dodge_chance:
        narrate(f"    {d['name']} dodges nimbly - MISS!")
        return

    damage = random.randint(3, 9) + a["strength"] // 2 + (a["level"] - 1)   # level adds power
    if heavy:
        damage = int(damage * 1.5)
    if random.randint(1, 100) <= a["charisma"]:            # Charisma: battle cry
        damage += 3
        narrate(f"    {a['name']} lets out a rallying battle cry! (+3 damage)", 0.7)
    if random.randint(1, 100) <= 5 + a["dexterity"] // 2:  # Dexterity: critical hit
        damage *= 2
        narrate("    CRITICAL HIT! Double damage!", 0.7)
    damage = max(1, damage - d["constitution"] // 5)       # Constitution: toughness
    if defender["defending"]:
        damage = max(1, damage // 2)
        narrate(f"    {d['name']} is braced for the blow - damage halved!", 0.7)

    actual = min(damage, defender["hp"])       # can't deal more than they have left
    defender["hp"] -= actual
    attacker["dealt"] += actual
    defender["taken"] += actual
    narrate(f"    {d['name']} takes {damage} damage!  {health_bar(defender['hp'], d['max_hp'])}")


def do_heal(fighter):
    """Drink a healing potion: restore a random amount (Wisdom makes it stronger)."""
    c = fighter["char"]
    amount = random.randint(6, 14) + c["wisdom"] // 2
    actual = min(amount, c["max_hp"] - fighter["hp"])
    fighter["hp"] += actual
    fighter["healed"] += actual
    fighter["heals_left"] -= 1
    narrate(f"  {c['name']} drinks a healing potion and recovers {actual} HP!  "
            f"{health_bar(fighter['hp'], c['max_hp'])}  "
            f"({fighter['heals_left']} potion{'s' if fighter['heals_left'] != 1 else ''} left)")


def do_defend(fighter):
    """Brace for impact: damage taken is halved until this fighter's next turn."""
    fighter["defending"] = True
    narrate(f"  {fighter['char']['name']} raises their guard and braces for the next blow.")


def do_flee(fighter):
    """Try to run away. Success ends the battle (the runner counts as the loser)."""
    name = fighter["char"]["name"]
    narrate(f"  {name} tries to flee the arena...")
    if random.randint(1, 100) <= flee_chance(fighter):
        fighter["fled"] = True
        narrate(f"    {name} escapes into the shadows!")
    else:
        narrate(f"    {name} is cornered and cannot escape! The turn is wasted.")


# ---------------------------------------------------------------------------
# Choosing actions: the computer (auto-battle / opponent) or the player
# ---------------------------------------------------------------------------

def cpu_choose_action(me):
    """Simple battle AI: heal when hurt, otherwise mostly attack."""
    health_ratio = me["hp"] / me["char"]["max_hp"]
    if health_ratio < 0.35 and me["heals_left"] > 0 and random.random() < 0.7:
        return "heal"
    roll = random.randint(1, 100)
    if roll <= 65:
        return "attack"
    elif roll <= 85:
        return "heavy"
    else:
        return "defend"


def print_fighter_status(fighter_a, fighter_b):
    """Show both fighters' health bars."""
    for f in (fighter_a, fighter_b):
        print(f"  {f['char']['name']:<20} {health_bar(f['hp'], f['char']['max_hp'])}")


def ask_player_action(me, foe):
    """Show the action menu and return the player's validated choice."""
    print()
    print_fighter_status(me, foe)
    while True:
        potions = f"{me['heals_left']} left" if me["heals_left"] else "none left"
        print(f"\n  Your move, {me['char']['name']}!")
        print("    [1] Attack        - a reliable strike")
        print("    [2] Heavy Strike  - hits much harder, but easier to dodge")
        print(f"    [3] Heal          - drink a potion ({potions})")
        print("    [4] Defend        - take half damage until your next turn")
        print(f"    [5] Flee          - {flee_chance(me)}% chance to escape (counts as a loss)")
        choice = ask_choice("  Choose your action (1-5): ", ["1", "2", "3", "4", "5"])
        if choice == "3":
            if me["heals_left"] <= 0:
                print("  You are out of potions! Choose something else.")
                continue
            if me["hp"] >= me["char"]["max_hp"]:
                print("  You are already at full health! Choose something else.")
                continue
        return {"1": "attack", "2": "heavy", "3": "heal", "4": "defend", "5": "flee"}[choice]


def take_turn(actor, target, player_controlled):
    """One fighter's turn: choose an action, then carry it out."""
    actor["defending"] = False        # a guard only lasts until your next turn
    if player_controlled:
        action = ask_player_action(actor, target)
    else:
        action = cpu_choose_action(actor)

    if action == "attack":
        do_attack(actor, target)
    elif action == "heavy":
        do_attack(actor, target, heavy=True)
    elif action == "heal":
        do_heal(actor)
    elif action == "defend":
        do_defend(actor)
    else:
        do_flee(actor)


# ---------------------------------------------------------------------------
# Running a whole battle
# ---------------------------------------------------------------------------

def run_battle(char_a, char_b, player_controls_a):
    """
    Fight until someone reaches 0 HP or flees. Each round the faster fighter
    (Dexterity + a d20 roll) acts first. If player_controls_a is True the
    human commands char_a; otherwise both fighters are computer controlled.
    Returns (winner_fighter, loser_fighter, rounds, how_it_ended).
    """
    fa, fb = make_fighter(char_a), make_fighter(char_b)

    show("\n" + "*" * 60)
    show("B A T T L E".center(60))
    show("*" * 60)
    for f in (fa, fb):
        c = f["char"]
        show(f"  {c['name']}  -  Level {c['level']} {c['race']} {c['class']}")
        show(f"     STR {c['strength']}  WIS {c['wisdom']}  DEX {c['dexterity']}  "
             f"CHA {c['charisma']}  CON {c['constitution']}   Record: {c['wins']}-{c['losses']}")
        if f is fa:
            show("                         --- VERSUS ---")
    if player_controls_a:
        show(f"\n  You command {char_a['name']}. Good luck!")
    narrate("", 1.0)

    rounds = 0
    while fa["hp"] > 0 and fb["hp"] > 0 and not fa["fled"] and not fb["fled"]:
        rounds += 1
        show(f"\n---------- ROUND {rounds} ----------")

        # Initiative: Dexterity + a d20 roll. Re-roll on ties.
        while True:
            roll_a = random.randint(1, 20) + char_a["dexterity"]
            roll_b = random.randint(1, 20) + char_b["dexterity"]
            if roll_a != roll_b:
                break
        order = [(fa, fb), (fb, fa)] if roll_a > roll_b else [(fb, fa), (fa, fb)]
        narrate(f"  {order[0][0]['char']['name']} is quicker and moves first!")

        for actor, target in order:
            take_turn(actor, target, player_controls_a and actor is fa)
            if target["hp"] <= 0 or actor["fled"]:
                break                      # the fight is over; no more turns

    # Work out who won and how
    if fa["fled"]:
        return fb, fa, rounds, "fled"
    if fb["fled"]:
        return fa, fb, rounds, "fled"
    if fa["hp"] <= 0:
        return fb, fa, rounds, "KO"
    return fa, fb, rounds, "KO"


# ---------------------------------------------------------------------------
# After the battle: growth, statistics and history
# ---------------------------------------------------------------------------

def grow_character(character, won):
    """
    Reward experience. Winners gain +1 in two random traits and an HP boost;
    losers learn from defeat with +1 in one trait and +1 HP.
    Returns a list of text lines describing what changed.
    """
    changes = []
    character["xp"] += 3 if won else 1
    traits_to_raise = 2 if won else 1
    candidates = [k for k in STAT_KEYS if character[k] < STAT_CAP]
    for key in random.sample(candidates, min(traits_to_raise, len(candidates))):
        character[key] += 1
        changes.append(f"{key.capitalize()} {character[key] - 1} -> {character[key]}")

    hp_gain = random.randint(2, 4) if won else 1
    character["max_hp"] += hp_gain
    changes.append(f"Max HP {character['max_hp'] - hp_gain} -> {character['max_hp']}")

    # Level up every 5 XP
    new_level = 1 + character["xp"] // 5
    if new_level > character["level"]:
        levels = new_level - character["level"]
        character["level"] = new_level
        character["max_hp"] += 3 * levels
        changes.append(f"LEVEL UP! Now level {new_level} (+{3 * levels} bonus Max HP)")
    return changes


def record_battle(winner, loser, rounds, how):
    """Update wins/losses, battle statistics and history for both characters."""
    outcomes = [(winner, loser, "WIN", "foe fled" if how == "fled" else "KO"),
                (loser, winner, "LOSS", "fled" if how == "fled" else "KO")]
    all_changes = {}
    for fighter, opponent, result, detail in outcomes:
        c = fighter["char"]
        c["battles"] += 1
        c["wins" if result == "WIN" else "losses"] += 1
        c["damage_dealt"] += fighter["dealt"]
        c["damage_taken"] += fighter["taken"]
        c["healing_done"] += fighter["healed"]
        add_history(c, result, opponent["char"]["name"], rounds, detail)
        all_changes[c["name"]] = grow_character(c, result == "WIN")
    return all_changes


def print_battle_results(winner, loser, rounds, how, changes):
    """Show the victory screen, battle statistics and character growth."""
    print("\n" + "=" * 60)
    if how == "fled":
        print(f"  {loser['char']['name']} fled the arena!")
    print(f"  VICTORY!  {winner['char']['name']} wins after {rounds} rounds!".center(60))
    print("=" * 60)
    for f, label in ((winner, "Winner"), (loser, "Defeated")):
        name = f["char"]["name"]
        print(f"\n  {label}: {name}")
        print(f"    HP left: {max(f['hp'], 0)}/{f['start_hp']}  |  "
              f"Damage dealt: {f['dealt']}  |  Damage taken: {f['taken']}  |  "
              f"Healed: {f['healed']}")
        print("    Growth: " + "; ".join(changes[name]))


# ===========================================================================
# STAGE 4 - BATTLE MENU, LEADERBOARD
# ===========================================================================

def menu_battle(characters):
    """Menu option 5: choose fighters and control style, fight, save results."""
    print_header("BATTLE ARENA")
    if len(characters) < 2:
        print("  Carfar say: You need at least 2 characters to hold a battle. Create more first!")
        return

    while True:
        # --- Step 1: who fights? ---
        print("\n  Carfar say:How should the fighters be chosen?")
        print("    [1] I will choose the two fighters")
        print("    [2] Random battle between two existing characters")
        pick_mode = ask_choice("  Your choice (1-2): ", ["1", "2"])
        if pick_mode == "1":
            print("\n  Choose the FIRST fighter:")
            char_a = choose_from_list(characters, "First fighter")
            others = [c for c in characters if c is not char_a]
            print(f"\n  First fighter: {char_a['name']}. Now choose the OPPONENT:")
            char_b = choose_from_list(others, "Opponent")
        else:
            char_a, char_b = random.sample(characters, 2)
            print(f"\n  Fate has chosen: {char_a['name']} vs {char_b['name']}!")

        # --- Step 2: who controls the action? ---
        print("\n  Carfar say:How would you like to fight?")
        print(f"    [1] Turn-based: I command {char_a['name']} (attack, heal, defend, flee...)")
        print("    [2] Automatic: sit back and watch the battle unfold")
        control_mode = ask_choice("  Your choice (1-2): ", ["1", "2"])

        # --- Step 3: fight, record and save ---
        winner, loser, rounds, how = run_battle(char_a, char_b, control_mode == "1")
        changes = record_battle(winner, loser, rounds, how)
        print_battle_results(winner, loser, rounds, how, changes)
        if save_characters(characters):
            print("\n  Battle results saved to the roster.")

        if not ask_yes_no("\n  Would you like to fight again?"):
            break


def menu_leaderboard(characters):
    """Menu option 6: rank everyone by wins (win rate breaks ties)."""
    print_header("LEADERBOARD")
    if not characters:
        print("  The roster is empty. Create a character first!")
        return
    ranked = sorted(characters,
                    key=lambda c: (c["wins"], c["wins"] / c["battles"] if c["battles"] else 0),
                    reverse=True)
    header = (f" {'Rank':<5}{'Name':<20} {'Class':<8} {'Lv':>2}  {'Wins':>4} {'Loss':>4} "
              f"{'Win%':>5}  {'Dmg dealt':>9}")
    print(header)
    print("-" * len(header))
    for rank, c in enumerate(ranked, start=1):
        medal = {1: "(1st)", 2: "(2nd)", 3: "(3rd)"}.get(rank, "")
        print(f" {rank:<5}{c['name']:<20} {c['class']:<8} {c['level']:>2}  {c['wins']:>4} "
              f"{c['losses']:>4} {win_rate_text(c):>5}  {c['damage_dealt']:>9}  {medal}")


# ===========================================================================
# STAGE 4 - STARTER ROSTER (so there is always something to test!)
# ===========================================================================

STARTER_NAMES = [
    "Aria Stormblade", "Brakka Ironfist", "Cinder", "Dorian Vale",
    "Elowen", "Fenwick Quickfoot", "Grunt", "Hexa the Wise",
]


def create_starter_roster():
    """
    Create 8 random characters and let them fight a few quiet practice battles
    so the leaderboard and history have something to show on the very first run.
    """
    global QUIET
    roster = [create_character(name) for name in STARTER_NAMES]
    QUIET = True                      # no printing / no waiting for practice fights
    try:
        for _ in range(12):
            char_a, char_b = random.sample(roster, 2)
            winner, loser, rounds, how = run_battle(char_a, char_b, False)
            record_battle(winner, loser, rounds, how)
    finally:
        QUIET = False
    return roster


# ===========================================================================
# STAGE 4 - MAIN MENU
# ===========================================================================

MENU_TEXT = """
  [1] Create a new character
  [2] List all characters
  [3] Search for a character
  [4] Delete a character
  [5] Battle arena
  [6] Leaderboard
  [7] Save & exit
"""


def main():
    """Load (or create) the roster, then run the menu until the player exits."""
    characters = load_characters()
    if characters is None:               # first ever launch: no CSV yet
        print("\n  First launch! Summoning a starter roster of heroes...")
        characters = create_starter_roster()
        save_characters(characters)

    print("\n" + "~" * 60)
    print("REALM OF CHAMPIONS".center(60))
    print("Character Manager & Battle Arena".center(60))
    print("~" * 60)
    print(f"  {len(characters)} character(s) loaded from {os.path.basename(DATA_FILE)}.")

    try:
        while True:
            print_header("MAIN MENU")
            print(MENU_TEXT)
            choice = ask_choice("  Carfar say: Choose an option (1-7): ", ["1", "2", "3", "4", "5", "6", "7"])
            if choice == "1":
                menu_create_character(characters)
            elif choice == "2":
                menu_list_characters(characters)
            elif choice == "3":
                menu_search_character(characters)
            elif choice == "4":
                menu_delete_character(characters)
            elif choice == "5":
                menu_battle(characters)
            elif choice == "6":
                menu_leaderboard(characters)
            else:
                break
    except (KeyboardInterrupt, EOFError):
        print("\n\n  Input closed - leaving the arena.")

    save_characters(characters)          # final safety save
    print("\n  Your champions are safely stored. Thanks for playing! see you next time!\n")


# Run the game only when this file is executed directly
if __name__ == "__main__":
    main()