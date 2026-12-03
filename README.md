<h1 align="center">website-parser</h1>

<p align="center">
  <b>Turn a recipe web page into clean JSON.</b><br>
  Give it a URL. Get one tidy recipe back.
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11+-blue">
  <img alt="No API key" src="https://img.shields.io/badge/API%20key-not%20needed-brightgreen">
  <img alt="77 tests" src="https://img.shields.io/badge/tests-77%20passing-brightgreen">
  <img alt="https only" src="https://img.shields.io/badge/https-only-informational">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> &nbsp;|&nbsp;
  <a href="#use">Use</a> &nbsp;|&nbsp;
  <a href="#output">Output</a> &nbsp;|&nbsp;
  <a href="#how-it-works">How it works</a> &nbsp;|&nbsp;
  <a href="#safety">Safety</a> &nbsp;|&nbsp;
  <a href="#known-limits">Known limits</a>
</p>

---

## What it does

```
https://example.com/a-recipe  -->  website-parser  -->  recipe JSON
```

- Reads one recipe web page from a URL
- Ignores the story, the menus, the advertisements and the comments
- Writes the same JSON format each time
- Uses your Claude login. No API key.

## Quick start

You need [Python 3.11+](https://www.python.org/), [uv](https://docs.astral.sh/uv/) and [Claude Code](https://claude.com/claude-code).

```sh
git clone https://github.com/ceciliarodriguez1/website-parser.git
cd website-parser
uv sync
claude    # one time only: log in, then exit
```

## Use

```sh
# Print the recipe in the terminal
uv run website-parser https://example.com/a-recipe

# Also save the recipe as a JSON file in the folder "recipes"
uv run website-parser https://example.com/a-recipe --out recipes/
```

> **Note**
> The program does not save a file unless you add `--out`.

### Options

| Option | Task |
|:--|:--|
| `--out FOLDER` | Save the recipe as a JSON file in the folder |
| `--id NUMBER` | Set the id of the recipe |
| `--model NAME` | Use a different Claude model, for example `sonnet` |
| `--allow-http` | Read an `http` URL, which has no encryption |

## Output

```json
{
  "source": "https://example.com/a-recipe",
  "id": 1,
  "name": "30-Minute, One-Pan Creamy Chicken Orzo",
  "tags": ["quick", "chicken"],
  "category": null,
  "serves": 4,
  "prep_minutes": 10,
  "cook_minutes": 20,
  "total_minutes": 30,
  "ingredients": "1.5 lb chicken breasts\n1 tsp smoked paprika",
  "recipe": "1. Sear chicken\n2. Slice chicken breasts into thinner strips.",
  "nutrition": {
    "kcal": 659,
    "fat_g": null,
    "saturated_fat_g": null,
    "carbs_g": null,
    "sugar_g": null,
    "fibre_g": null,
    "protein_g": null,
    "salt_g": null
  },
  "active": true
}
```

| Field | Rule |
|:--|:--|
| `source` | The URL that you gave |
| `id` | 1. With `--out`, the next free number in the folder |
| `active` | Always `true` |
| All other fields | The value from the page, or `null` if the page does not give a value |

## How it works

```
 URL --> 1. download --> 2. read --> 3. Claude --> 4. check --> 5. print --> JSON
```

| Step | File | Task |
|:-:|:--|:--|
| 1 | `loader.py` | Checks the URL and downloads the page |
| 2 | `extract.py`, `_worker.py` | Reads the recipe data and the text in a separate process |
| 3 | `fields.py` | Runs `claude -p`, and Claude returns the fields |
| 4 | `schema.py` | Checks the fields against the recipe format |
| 5 | `store.py`, `cli.py` | Adds `source`, `id` and `active`, then prints the JSON |

Many recipe websites put the recipe in a data block for programs (JSON-LD). The program gives this block and the text of the page to Claude.

## Safety

| Risk | Guard |
|:--|:--|
| Leaked secrets | No key, token or login is in the code. Git ignores results, saved pages and `.env`. |
| URL to a private network | The program refuses private and local addresses, and checks each redirect. |
| DNS rebinding | The program looks up each host name one time and connects only to the checked address. |
| No encryption | The program accepts only `https` URLs, unless you add `--allow-http`. It always refuses a redirect from `https` to `http`. |
| Wrong content | The program accepts only HTML content. |
| Personal data | The program sends no cookies and no login. It refuses a URL that contains a password. |
| Damaged page | A separate process reads the page. A damaged page gives a clear error. |
| Scripts in the page | The program never runs JavaScript. It does not read scripts or styles. |
| Page that gives instructions to Claude | Claude gets no tools. The program shows a warning. |
| Result with bad content | The program refuses fields that are too long and numbers that are negative. |
| Slow or very large page | Limits: 5 MB, 30 seconds to download, 30 seconds to read, 300 seconds for Claude. |

## Known limits

- Some websites build the page with JavaScript. The program cannot read those pages.
- Some websites block programs or need a login. The program shows an error.
- The program uses only the first 60,000 characters of the page text. It shows a warning if it cuts the text.
- The guard against instructions in a page decreases the risk, but it is not perfect. The worst result is a wrong recipe value.
- The program is not an antivirus program. It cannot tell you that a website is clean.
- The memory limit of 2 GB works on Linux only.
- Each run uses the usage limit of your Claude account.
- Obey the terms of use of each website.

## Tests

```sh
uv run pytest
```

---

<p align="center">
  See also <a href="https://github.com/ceciliarodriguez1/pdf-parser">pdf-parser</a>, which does the same task for recipe PDF files.
</p>
