from agent import Agent

SCENARIOS = [
    [
        "Hi",
        "my account number is ACC1001",
        "my name is Nithin Jain and DOB is 1990-05-14",
        "pay full amount",
        "cardholder Nithin Jain card 4532015112830366 expiry 12/2027 cvv 123",
    ]
]


def main() -> None:
    for index, turns in enumerate(SCENARIOS, start=1):
        agent = Agent()
        print(f"\nScenario {index}")
        for turn in turns:
            print(f"User: {turn}")
            print(f"Agent: {agent.next(turn)['message']}")


if __name__ == "__main__":
    main()
