"""The command line program."""

import argparse
import sys
from pathlib import Path

from . import extract, fields, loader, store


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="website-parser",
        description="Read a recipe web page and print the recipe as JSON.",
    )
    parser.add_argument("url", help="URL of the web page that has the recipe")
    parser.add_argument("--out", type=Path, help="folder to save the recipe JSON file in")
    parser.add_argument(
        "--id", type=int,
        help="id of the recipe (default: 1, or the next free number in the --out folder)",
    )
    parser.add_argument("--model", help="Claude model, for example sonnet or opus")
    parser.add_argument(
        "--allow-http", action="store_true",
        help="read an http URL, which has no encryption (the default is https only)",
    )
    args = parser.parse_args(argv)

    try:
        page = loader.load(args.url, allow_http=args.allow_http)
        extracted = extract.extract(page.data, charset=page.charset)
        found = fields.from_page(
            extracted.title, extracted.text, extracted.recipe_data, model=args.model
        )
    except (loader.LoadError, extract.ExtractError, fields.FieldsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if not found.fields.ingredients.strip() and not found.fields.recipe.strip():
        print("Error: The program found no recipe on the page.", file=sys.stderr)
        return 1

    for warning in extracted.warnings + found.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    if args.id is not None:
        recipe_id = args.id
    elif args.out:
        recipe_id = store.next_id(args.out)
    else:
        recipe_id = 1
    recipe = store.build(found.fields, source=page.source, recipe_id=recipe_id)

    # Print the recipe. Save a file only if the user gives --out.
    sys.stdout.write(store.to_json(recipe))
    if args.out:
        path = store.save(recipe, args.out)
        print(f"Saved: {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
