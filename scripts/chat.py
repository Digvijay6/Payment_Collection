from __future__ import annotations

from agent import Agent


def main() -> None:
    agent = Agent()
    print("Payment Collection Agent. Press Ctrl+C to exit.")
    while True:
        user_input = input("You: ")
        print(f"Agent: {agent.next(user_input)['message']}")


if __name__ == "__main__":
    main()

