#!/usr/bin/env python3
"""
Plotto Conflict Registry - A system for managing Plotto conflicts with prelinks and postlinks.

Usage example:
    # Load all conflicts from HTML
    load_conflicts_from_html('plotto-mf.html')

    # Get a specific conflict
    conflict = Conflict.get_by_id('347a')

    # Get a conflict with its prelinks and postlinks
    conflict_set = Conflict.get_conflict_set('347a')
    main = conflict_set['main']
    prelinks = conflict_set['prelinks']  # List of Conflict objects
    postlinks = conflict_set['postlinks']  # List of Conflict objects
"""

import json
import re
from datetime import datetime

from bs4 import BeautifulSoup


class Conflict:
    _registry = {}  # Class variable to store all conflicts

    def __init__(self, conflict_id, description, prelinks=None, postlinks=None):
        self.conflict_id = conflict_id
        self.description = description
        # Store full link objects with instructions
        self.prelinks = prelinks or []
        self.postlinks = postlinks or []

        # Auto-register when created
        Conflict._registry[conflict_id] = self

    @classmethod
    def get_conflict_set(cls, conflict_id):
        """Get a conflict and its prelinks/postlinks as Conflict objects.

        Returns:
            dict with keys: 'main', 'prelinks', 'postlinks'
            or None if conflict not found
        """
        main = cls._registry.get(conflict_id)
        if not main:
            return None

        return {
            "main": main,
            "prelinks": [
                cls._registry.get(link["id"] if isinstance(link, dict) else link)
                for link in main.prelinks
                if cls._registry.get(link["id"] if isinstance(link, dict) else link)
            ],
            "postlinks": [
                cls._registry.get(link["id"] if isinstance(link, dict) else link)
                for link in main.postlinks
                if cls._registry.get(link["id"] if isinstance(link, dict) else link)
            ],
        }

    @classmethod
    def get_by_id(cls, conflict_id):
        """Get a conflict by its ID."""
        return cls._registry.get(conflict_id)

    @classmethod
    def get_all_ids(cls):
        """Get all registered conflict IDs."""
        return list(cls._registry.keys())

    @classmethod
    def clear_registry(cls):
        """Clear all registered conflicts (useful for testing)."""
        cls._registry.clear()

    def __repr__(self):
        return f"Conflict('{self.conflict_id}', prelinks={len(self.prelinks)}, postlinks={len(self.postlinks)})"

    def __str__(self):
        return f"{self.conflict_id}: {self.description[:50]}..."


def load_conflicts_from_html(filename):
    """Load all conflicts from Plotto HTML file and create Conflict objects.

    Args:
        filename: Path to the Plotto HTML file

    Returns:
        int: Number of conflicts loaded
    """
    print(f"Loading conflicts from {filename}...")

    # Clear existing registry
    Conflict.clear_registry()

    # Parse HTML and create Conflict objects
    conflicts_data = _parse_html(filename)

    created_count = 0
    for conflict_data in conflicts_data:
        try:
            Conflict(
                conflict_id=conflict_data["id"],
                description=conflict_data["description"],
                prelinks=conflict_data["prelinks"],
                postlinks=conflict_data["postlinks"],
            )
            created_count += 1
        except Exception as e:
            print(f"Error creating conflict {conflict_data.get('id', 'unknown')}: {e}")

    print(f"Successfully loaded {created_count} conflicts")
    return created_count


def _parse_html(filename):
    """Internal function to parse the Plotto HTML file."""

    with open(filename, "r", encoding="utf-8") as f:
        html_content = f.read()

    soup = BeautifulSoup(html_content, "html.parser")
    conflicts = []

    # Find all conflict divs directly (they have both id and class="conflict")
    conflict_divs = soup.find_all("div", class_="conflict")

    for conflict_div in conflict_divs:
        conflict_num = conflict_div.get("id")
        if not conflict_num:
            continue

        # Find the conflictid div to confirm the number
        conflictid_div = conflict_div.find("div", class_="conflictid")
        if conflictid_div:
            conflict_num = conflictid_div.get_text().strip()

        # Find description
        desc_div = conflict_div.find("div", class_="desc")
        if not desc_div:
            continue

        description = desc_div.get_text().strip()
        description = re.sub(r"\s+", " ", description)  # Normalize whitespace

        if not description or len(description) < 10:
            continue

        # Find prelinks and postlinks
        prelinks_div = conflict_div.find("div", class_="prelinks")
        postlinks_div = conflict_div.find("div", class_="postlinks")

        # Extract links
        prelinks = _extract_links_from_div(prelinks_div) if prelinks_div else []
        postlinks = _extract_links_from_div(postlinks_div) if postlinks_div else []

        # Create conflict with 'a' suffix (Plotto convention)
        conflict_id = f"{conflict_num}a"

        conflicts.append(
            {
                "id": conflict_id,
                "description": description,
                "prelinks": prelinks,
                "postlinks": postlinks,
            }
        )

    return conflicts


def _extract_links_from_div(div):
    """Extract conflict links from a div, including any instructions."""
    if not div:
        return []

    links = []
    link_elements = div.find_all("a", class_="clink")

    for link_elem in link_elements:
        link_text = link_elem.get_text().strip()
        link_objects = _parse_conflict_references(link_text)
        links.extend(link_objects)

    return links


def _parse_conflict_references(text):
    """Parse conflict references from text, returning objects with id and instructions.

    Examples:
    - '1296' -> [{'id': '1296a', 'instructions': None}]
    - '1244b' -> [{'id': '1244b', 'instructions': None}]
    - '1054 ch A to B' -> [{'id': '1054a', 'instructions': 'ch A to B'}]
    - '23a, b' -> [{'id': '23a', 'instructions': None}, {'id': '23b', 'instructions': None}]
    """
    # Clean up the text
    text = text.strip()

    # Check for instructions (like "ch A to B")
    instructions = None
    if " ch " in text:
        parts = text.split(" ch ", 1)
        text = parts[0].strip()
        instructions = "ch " + parts[1].strip()

    refs = []

    # Handle comma-separated cases like "23a, b"
    if "," in text:
        parts = [part.strip() for part in text.split(",")]
        base_match = re.match(r"^(\d+)([a-z]?)$", parts[0])
        if base_match:
            base_num = base_match.group(1)
            first_letter = base_match.group(2) or "a"

            # First reference
            refs.append(
                {"id": f"{base_num}{first_letter}", "instructions": instructions}
            )

            # Additional letters
            for part in parts[1:]:
                if re.match(r"^[a-z]$", part):
                    refs.append(
                        {"id": f"{base_num}{part}", "instructions": instructions}
                    )
        return refs

    # Handle simple cases like "1296", "1244b"
    if re.match(r"^\d+[a-z]?$", text):
        # If it's just a number, add 'a' suffix
        if re.match(r"^\d+$", text):
            conflict_id = f"{text}a"
        else:
            conflict_id = text

        return [{"id": conflict_id, "instructions": instructions}]

    # If nothing matches, return empty list
    return []


def save_to_json(filename="conflicts.json"):
    """Save all conflicts to a JSON file for later use."""
    import os

    # Ensure the file is saved in the api_scripts directory
    if not os.path.dirname(filename):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        filename = os.path.join(script_dir, filename)

    data = {
        "conflicts": {},
        "metadata": {
            "total_count": len(Conflict._registry),
            "generated_at": datetime.now().isoformat(),
        },
    }

    for conflict_id, conflict in Conflict._registry.items():
        data["conflicts"][conflict_id] = {
            "description": conflict.description,
            "prelinks": conflict.prelinks,
            "postlinks": conflict.postlinks,
        }

    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(Conflict._registry)} conflicts to {filename}")


if __name__ == "__main__":
    # Example usage
    count = load_conflicts_from_html("plotto-mf.html")
    print(f"Loaded {count} conflicts")

    # Test a specific conflict
    conflict = Conflict.get_by_id("364d")
    if conflict:
        print(f"\nExample conflict: {conflict}")

    # Export to JSON
    save_to_json()
