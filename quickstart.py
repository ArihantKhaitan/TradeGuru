#!/usr/bin/env python3
"""
Quick Start — Validates your setup and runs a test cycle.
Run this first to make sure everything works.

Usage: python quickstart.py
"""
import sys
import os


def check(label: str, condition: bool, fix: str = ""):
    status = "✅" if condition else "❌"
    print(f"  {status} {label}")
    if not condition and fix:
        print(f"     → {fix}")
    return condition


def main():
    print("\n🔍 TradeGuru Setup Check\n")
    all_good = True

    # 1. Python version
    v = sys.version_info
    all_good &= check(
        f"Python {v.major}.{v.minor}.{v.micro}",
        v.major == 3 and v.minor >= 10,
        "Need Python 3.10+. Download from python.org"
    )

    # 2. .env file
    has_env = os.path.exists(".env")
    all_good &= check(
        ".env file exists",
        has_env,
        "Run: cp .env.example .env  then fill in your API keys"
    )

    if has_env:
        from dotenv import load_dotenv
        load_dotenv()

        # 3. API keys
        all_good &= check(
            "ANTHROPIC_API_KEY set",
            bool(os.getenv("ANTHROPIC_API_KEY")),
            "Get your key from console.anthropic.com"
        )
        all_good &= check(
            "GROWW_API_KEY set",
            bool(os.getenv("GROWW_API_KEY")),
            "Get your key from groww.in/trade-api"
        )

    # 4. Dependencies
    deps = {
        "anthropic": "pip install anthropic",
        "pandas": "pip install pandas",
        "ta": "pip install ta",
        "pyotp": "pip install pyotp",
        "rich": "pip install rich",
    }

    print("\n  Dependencies:")
    for pkg, install_cmd in deps.items():
        try:
            __import__(pkg)
            check(f"  {pkg}", True)
        except ImportError:
            all_good &= check(f"  {pkg}", False, install_cmd)

    # 5. Optional: growwapi
    print("\n  Broker SDK:")
    try:
        __import__("growwapi")
        check("  growwapi (Groww SDK)", True)
    except ImportError:
        check(
            "  growwapi (Groww SDK)",
            False,
            "pip install growwapi — needed for live trading, paper mode works without it"
        )

    # 6. Optional: telegram
    try:
        __import__("telegram")
        check("  python-telegram-bot", True)
    except ImportError:
        print("  ⚠️  python-telegram-bot not installed (optional, for alerts)")

    # Summary
    print("\n" + "=" * 50)
    if all_good:
        print("✅ All checks passed! Ready to run.\n")
        print("Next steps:")
        print("  1. python agent.py --mode paper --once   # Test single cycle")
        print("  2. python agent.py --mode paper           # Run paper trading")
        print("  3. python agent.py --mode live             # Real money (be careful!)")
    else:
        print("❌ Some checks failed. Fix the issues above, then run this again.\n")
        print("Quick fix: pip install -r requirements.txt")

    print()


if __name__ == "__main__":
    main()
