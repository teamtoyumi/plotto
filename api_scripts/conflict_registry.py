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
        return f"Conflict('{self.conflict_id}', prelinks={len(self.prelink_numbers)}, postlinks={len(self.postlink_numbers)})"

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
                prelink_numbers=conflict_data["prelinks"],
                postlink_numbers=conflict_data["postlinks"],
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

    # Find all conflict IDs
    conflict_id_divs = soup.find_all("div", class_="conflictid")

    for conflict_div in conflict_id_divs:
        conflict_num = conflict_div.get_text().strip()

        # Look for the description div
        desc_div = None
        current = conflict_div.next_sibling
        steps = 0
        while current and steps < 10:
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

        if not description or len(description) < 10:
            continue

        # Find prelinks and postlinks
        prelinks_div = _find_div_with_class(conflict_div, ["prelinks", "indent"])
        postlinks_div = _find_div_with_class(
            desc_div, ["postlinks", "indent"], forward=True
        )

        # Handle subids (a, b, c) and their specific links
        if prelinks_div:
            subid_elements = prelinks_div.find_all("span", class_="subid")
            if subid_elements:
                # Handle each subid separately
                for subid_span in subid_elements:
                    subid = subid_span.get_text().strip()
                    conflict_id = f"{conflict_num}{subid}"

                    # Find prelinks for this specific subid
                    prelinks = _extract_links_after_subid(subid_span)
                    postlinks = (
                        _extract_links_from_div(postlinks_div) if postlinks_div else []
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
                # No subids, treat as 'a'
                conflict_id = f"{conflict_num}a"
                prelinks = _extract_links_from_div(prelinks_div)
                postlinks = (
                    _extract_links_from_div(postlinks_div) if postlinks_div else []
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
            postlinks = _extract_links_from_div(postlinks_div) if postlinks_div else []

            conflicts.append(
                {
                    "id": conflict_id,
                    "description": description,
                    "prelinks": [],
                    "postlinks": postlinks,
                }
            )

    return conflicts


def _find_div_with_class(start_element, target_classes, forward=False):
    """Find a div with specific classes starting from an element."""
    current = start_element.next_sibling if forward else start_element.previous_sibling
    steps = 0

    while current and steps < 10:
        if hasattr(current, "get") and current.get("class") == target_classes:
            return current
        current = current.next_sibling if forward else current.previous_sibling
        steps += 1

    return None


def _extract_links_after_subid(subid_span):
    """Extract links that follow a subid span."""
    links = []
    current = subid_span.next_sibling

    while current and (
        not hasattr(current, "get") or current.get("class") != ["subid"]
    ):
        if hasattr(current, "find_all"):
            link_elements = current.find_all("a", class_="clink")
            for link in link_elements:
                link_refs = _parse_conflict_references(link.get_text().strip())
                links.extend(link_refs)
        current = current.next_sibling

    return links


def _extract_links_from_div(div):
    """Extract conflict links from a div."""
    if not div:
        return []

    links = []
    link_elements = div.find_all("a", class_="clink")

    for link_elem in link_elements:
        link_text = link_elem.get_text().strip()
        conflict_refs = _parse_conflict_references(link_text)
        links.extend(conflict_refs)

    return links


def _parse_conflict_references(text):
    """Parse conflict references from text like '850a, b' or '2b, c, d, e, g, h'."""
    refs = []

    # Remove extra text
    text = re.sub(r"\s+ch\s+.*$", "", text)
    text = re.sub(r"\s+-\*$", "", text)

    # Extract base number and first letter
    base_match = re.match(r"^(\d+)([a-z]?)", text)
    if not base_match:
        return refs

    base_num = base_match.group(1)
    first_letter = base_match.group(2) or "a"

    # Add the first reference
    refs.append(f"{base_num}{first_letter}")

    # Find additional letters after commas
    remaining_text = text[len(base_match.group(0)) :]
    letter_matches = re.findall(r",\s*([a-z])", remaining_text)
    for letter in letter_matches:
        refs.append(f"{base_num}{letter}")

    return refs


# Example usage and testing
if __name__ == "__main__":
    # Load all conflicts
    count = load_conflicts_from_html("plotto-mf.html")

    if count > 0:
        print(f"\nExample usage:")
        print("=" * 40)

        # Get a conflict with links
        conflict = Conflict.get_by_id("364d")
        if conflict:
            print(f"Conflict: {conflict.conflict_id}")
            print(f"Description: {conflict.description[:100]}...")
            print(f"Prelinks: {conflict.prelink_numbers}")
            print(f"Postlinks: {conflict.postlink_numbers}")

            # Get the full conflict set
            conflict_set = Conflict.get_conflict_set("364d")
            if conflict_set:
                print(f"\nFull conflict set:")
                print(f"Main: {conflict_set['main'].conflict_id}")
                print(f"Prelinks: {[c.conflict_id for c in conflict_set['prelinks']]}")
                print(
                    f"Postlinks: {[c.conflict_id for c in conflict_set['postlinks']]}"
                )

        # Test total count
        all_ids = Conflict.get_all_ids()
        print(f"\nTotal conflicts in registry: {len(all_ids)}")
    else:
        print("No conflicts loaded!")
