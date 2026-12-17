# Ashu's own practice file - the agent logic rebuilt in small functions.
# is_big / is_first_time / count_risks / decide mirror src/agent.py.


def is_big(amount, median):
    med = median * 3
    if amount > med:
        return True
    else:
        return False


def is_first_time(previous_count):
    if previous_count == 0:
        return True
    else:
        return False


def count_risks(amount, median, previous_count):
    count = 0

    if is_big(amount, median):
        count = count + 1
    if is_first_time(previous_count):
        count = count + 1
    return count


def decide(risk_count):
    if risk_count >= 2:
        return "Hold and escalate"
    elif risk_count == 1:
        return "Flag for monitoring"
    else:
        return "Allow"


alerts = [(48500, 610, 0), (520, 750, 2), (48500, 610, 2), (520, 750, 0)]

for amount, median, previous_count in alerts:
    print(decide(count_risks(amount, median, previous_count)))
