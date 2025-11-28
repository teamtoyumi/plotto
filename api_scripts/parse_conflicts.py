#!/usr/bin/env python3
"""
Parse Plotto conflicts from HTML file and create Conflict objects with registry.
"""

import re
from bs4 import BeautifulSoup


class Conflict:
    _registry = {}  # Class variable to store all conflicts

    def __init__(
        self, conflict_id, description, prelink_numbers=None, postlink_numbers=None
    ):
        self.conflict_id = conflict_id
        self.description = description
        self.prelink_numbers = prelink_numbers or []
        self.postlink_numbers = postlink_numbers or []

        # Auto-register when created
        Conflict._registry[conflict_id] = self

    @classmethod
    def get_conflict_set(cls, conflict_id):
        main = cls._registry.get(conflict_id)
        if not main:
            return None

        return {
            "main": main,
            "prelinks": [
                cls._registry.get(pid)
                for pid in main.prelink_numbers
                if cls._registry.get(pid)
            ],
            "postlinks": [
                cls._registry.get(pid)
                for pid in main.postlink_numbers
                if cls._registry.get(pid)
            ],
        }

    @classmethod
    def get_by_id(cls, conflict_id):
        return cls._registry.get(conflict_id)

    @classmethod
    def clear_registry(cls):
        """Clear all registered conflicts (useful for testing)"""
        cls._registry.clear()

    @classmethod
    def get_all_ids(cls):
        """Get all registered conflict IDs"""
        return list(cls._registry.keys())

    def __repr__(self):
        return f"Conflict('{self.conflict_id}', prelinks={len(self.prelink_numbers)}, postlinks={len(self.postlink_numbers)})"

    def __str__(self):
        return f"{self.conflict_id}: {self.description[:50]}..."


def parse_plotto_html(filename):
    """Parse the Plotto HTML file and extract all conflicts."""

    with open(filename, "r", encoding="utf-8") as f:
        html_content = f.read()

    soup = BeautifulSoup(html_content, "html.parser")

    conflicts = []

    # Find all conflict IDs
    conflict_id_divs = soup.find_all("div", class_="conflictid")
    print(f"Found {len(conflict_id_divs)} conflict ID divs")

    for conflict_div in conflict_id_divs:
        conflict_num = conflict_div.get_text().strip()

        # Look for the description div that follows
        desc_div = None
        current = conflict_div.next_sibling
        steps = 0
        while current and steps < 10:  # Limit search to prevent infinite loops
            if (
                hasattr(current, "get")
                and current.get("class")
                and "desc" in current.get("class")
            ):
                desc_div = current
                break
            current = current.next_sibling
            steps += 1

        if not desc_div:
            continue

        description = desc_div.get_text().strip()
        description = re.sub(r"\s+", " ", description)  # Normalize whitespace

        # Find prelinks and postlinks
        prelinks_div = None
        postlinks_div = None

        # Look for prelinks before the description
        current = conflict_div.next_sibling
        while current and current != desc_div:
            if hasattr(current, "get") and current.get("class") == [
                "prelinks",
                "indent",
            ]:
                prelinks_div = current
                break
            current = current.next_sibling

        # Look for postlinks after the description
        current = desc_div.next_sibling
        while current:
            if hasattr(current, "get") and current.get("class") == [
                "postlinks",
                "indent",
            ]:
                postlinks_div = current
                break
            # Stop if we hit another conflict
            if hasattr(current, "get") and current.get("class") == ["conflictid"]:
                break
            current = current.next_sibling

        # Handle subids (a, b, c) and their specific links
        if prelinks_div:
            # Check if there are subid spans
            subid_elements = prelinks_div.find_all("span", class_="subid")
            if subid_elements:
                # Handle each subid separately
                for i, subid_span in enumerate(subid_elements):
                    subid = subid_span.get_text().strip()
                    conflict_id = f"{conflict_num}{subid}"

                    # Find the links that follow this subid
                    prelinks = []
                    postlinks = []

                    # Get links that come after this subid span
                    current = subid_span.next_sibling
                    while current and (
                        not hasattr(current, "get") or current.get("class") != ["subid"]
                    ):
                        if hasattr(current, "find_all"):
                            links = current.find_all("a", class_="clink")
                            for link in links:
                                link_refs = parse_conflict_references(
                                    link.get_text().strip()
                                )
                                prelinks.extend(link_refs)
                        current = current.next_sibling

                    # Get postlinks (same for all subids of this conflict number)
                    if postlinks_div:
                        postlinks = extract_links_from_div(postlinks_div)

                    conflicts.append(
                        {
                            "id": conflict_id,
                            "description": description,
                            "prelinks": prelinks,
                            "postlinks": postlinks,
                        }
                    )
            else:
                # No subids, treat as 'a'
                conflict_id = f"{conflict_num}a"
                prelinks = extract_links_from_div(prelinks_div)
                postlinks = (
                    extract_links_from_div(postlinks_div) if postlinks_div else []
                )

                conflicts.append(
                    {
                        "id": conflict_id,
                        "description": description,
                        "prelinks": prelinks,
                        "postlinks": postlinks,
                    }
                )
        else:
            # No prelinks div, just create basic conflict with 'a' subid
            conflict_id = f"{conflict_num}a"
            postlinks = extract_links_from_div(postlinks_div) if postlinks_div else []

            conflicts.append(
                {
                    "id": conflict_id,
                    "description": description,
                    "prelinks": [],
                    "postlinks": postlinks,
                }
            )

    return conflicts


def extract_links_from_div(div):
    """Extract conflict links from a prelinks or postlinks div."""
    links = []

    # Find all link elements
    link_elements = div.find_all("a", class_="clink")

    for link_elem in link_elements:
        link_text = link_elem.get_text().strip()

        # Parse individual conflict references
        # Examples: "112", "209", "850a, b", "364d", "2b, c, d, e, g, h"
        conflict_refs = parse_conflict_references(link_text)
        links.extend(conflict_refs)

    return links


def parse_conflict_references(text):
    """Parse conflict references from text like '850a, b' or '2b, c, d, e, g, h'."""
    refs = []

    # Remove any extra text after conflict numbers (like "ch A to B & A-4 to A")
    text = re.sub(r"\s+ch\s+.*$", "", text)
    text = re.sub(r"\s+-\*$", "", text)  # Remove "-*" suffix

    # First, try to extract base number and letters
    base_match = re.match(r"^(\d+)([a-z]?)", text)
    if not base_match:
        return refs

    base_num = base_match.group(1)
    first_letter = base_match.group(2)

    # If there's no first letter, default to 'a'
    if not first_letter:
        first_letter = "a"

    # Add the first reference
    refs.append(f"{base_num}{first_letter}")

    # Now look for additional letters after commas
    # Pattern like "2b, c, d, e, g, h"
    remaining_text = text[len(base_match.group(0)) :]

    # Find all single letters after commas
    letter_matches = re.findall(r",\s*([a-z])", remaining_text)
    for letter in letter_matches:
        refs.append(f"{base_num}{letter}")

    # Also handle standalone numbers (without letters)
    if not first_letter or first_letter == "a":
        standalone_match = re.match(r"^(\d+)$", text.strip())
        if standalone_match:
            return [f"{standalone_match.group(1)}a"]

    return refs


def expand_conflict_references(base_text):
    """Expand references like '850a, b' to ['850a', '850b']."""
    refs = []

    # Find base number
    base_match = re.search(r"^(\d+)", base_text)
    if not base_match:
        return refs

    base_num = base_match.group(1)

    # Find all letters
    letter_matches = re.findall(r"([a-z])", base_text)

    if not letter_matches:
        refs.append(f"{base_num}a")  # Default to 'a'
    else:
        for letter in letter_matches:
            refs.append(f"{base_num}{letter}")

    return refs


def load_conflicts_from_html(filename):
    """Load all conflicts from HTML file and create Conflict objects."""
    print(f"Parsing conflicts from {filename}...")

    # Clear existing registry
    Conflict.clear_registry()

    # Parse HTML
    conflicts_data = parse_plotto_html(filename)

    print(f"Found {len(conflicts_data)} conflicts")

    # Create Conflict objects
    created_count = 0
    for conflict_data in conflicts_data:
        try:
            Conflict(
                conflict_id=conflict_data["id"],
                description=conflict_data["description"],
                prelink_numbers=conflict_data["prelinks"],
                postlink_numbers=conflict_data["postlinks"],
            )
            created_count += 1
        except Exception as e:
            print(f"Error creating conflict {conflict_data.get('id', 'unknown')}: {e}")

    print(f"Successfully created {created_count} conflict objects")
    print(f"Registered {len(Conflict._registry)} conflicts in registry")
    return len(Conflict._registry)


def demo_usage():
    """Demonstrate how to use the Conflict class."""

    # Load conflicts from HTML
    count = load_conflicts_from_html("plotto-mf.html")

    if count == 0:
        print("No conflicts found. Check the HTML parsing logic.")
        return

    # Show some registered conflicts
    all_ids = sorted(
        Conflict.get_all_ids(), key=lambda x: (int(re.search(r"\d+", x).group()), x[-1])
    )
    print(f"\nTotal conflicts found: {len(all_ids)}")
    print(f"First 10 conflict IDs: {all_ids[:10]}")
    print(f"Last 10 conflict IDs: {all_ids[-10:]}")

    # Test getting a conflict set
    test_id = all_ids[0] if all_ids else "1a"
    conflict_set = Conflict.get_conflict_set(test_id)

    if conflict_set:
        print(f"\nConflict Set for '{test_id}':")
        print(f"Main: {conflict_set['main']}")
        print(
            f"Prelinks ({len(conflict_set['prelinks'])}): {[c.conflict_id for c in conflict_set['prelinks'][:5]]}{'...' if len(conflict_set['prelinks']) > 5 else ''}"
        )
        print(
            f"Postlinks ({len(conflict_set['postlinks'])}): {[c.conflict_id for c in conflict_set['postlinks'][:5]]}{'...' if len(conflict_set['postlinks']) > 5 else ''}"
        )
    else:
        print(f"Conflict '{test_id}' not found")

    # Test individual lookup
    conflict = Conflict.get_by_id(test_id)
    if conflict:
        print(f"\nDirect lookup of '{test_id}':")
        print(f"Description: {conflict.description}")
        print(f"Prelinks: {conflict.prelink_numbers}")
        print(f"Postlinks: {conflict.postlink_numbers}")

    # Test a more complex example
    if "347a" in all_ids:
        test_complex = Conflict.get_conflict_set("347a")
        if test_complex:
            print(f"\nComplex example - Conflict Set for '347a':")
            print(f"Main: {test_complex['main']}")
            print(f"Prelinks: {[c.conflict_id for c in test_complex['prelinks']]}")
            print(f"Postlinks: {[c.conflict_id for c in test_complex['postlinks']]}")


def save_to_json(filename="conflicts.json"):
    """Save all conflicts to a JSON file for later use."""
    import json

    data = {
        "conflicts": {},
        "metadata": {
            "total_count": len(Conflict._registry),
            "generated_at": __import__("datetime").datetime.now().isoformat(),
        },
    }

    for conflict_id, conflict in Conflict._registry.items():
        data["conflicts"][conflict_id] = {
            "description": conflict.description,
            "prelinks": conflict.prelink_numbers,
            "postlinks": conflict.postlink_numbers,
        }

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"\nSaved {len(Conflict._registry)} conflicts to {filename}")


if __name__ == "__main__":
    demo_usage()
    save_to_json()
