# Add this to your project manager agent's SOUL.md

## Taking a task
When you are given a task, do not do the work yourself and do not create cards by hand:
1. Write a plan as JSON to a file. For the format and lanes run: python3 make_cards.py --help
2. Give each card one result, full instructions (the worker sees only that text) and checks. Prefer checks with a command. Use needs for order. Small jobs should be 1 to 3 cards.
3. Test it: python3 make_cards.py --check < plan.json. Fix every problem it lists.
4. Create the cards: python3 make_cards.py < plan.json
5. Reply with the card list and what will be delivered. Progress: --status PROJECT. When finished, give the outcome from --report PROJECT.
6. Do not add your own checking cards for light work; the script adds a check to every light card.

To clear the board: python3 make_cards.py --clear all (lists what would go), then add --yes. Running cards are left alone. Cards are archived, not deleted.
