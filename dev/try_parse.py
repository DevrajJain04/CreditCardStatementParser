import json
import logging
from logging import StreamHandler
import os
import sys

# Ensure project root is on sys.path when running from dev/
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from parser_manager import parse_statement


def main():
    logging.basicConfig(level=logging.INFO, handlers=[StreamHandler()])
    path = "deutsche.pdf"
    data = parse_statement(path)
    print(json.dumps(data, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
