"""Stable, non-repeating robot names within each table."""
import secrets

ROBOT_NAMES = (
    'C-3PO', 'R2-D2', 'Astro Boy', 'WALL-E', 'EVE', 'Bender', 'Data',
    'Baymax', 'Johnny 5', 'K-2SO', 'BB-8', 'Chopper', 'GLaDOS',
    'Wheatley', 'HAL 9000', 'Marvin', 'TARS', 'CASE', 'Robby the Robot',
    'The Iron Giant', 'Optimus Prime', 'Bumblebee', 'Rosie', 'Mega Man',
    'Clank', 'R.O.B.', 'T-800', 'KITT', 'Cortana', 'HK-47',
)

def robot_name(players):
    used = {p.name.casefold() for p in players if p}
    choices = [name for name in ROBOT_NAMES if name.casefold() not in used]
    return secrets.choice(choices) if choices else 'Robot-' + secrets.token_hex(3)
