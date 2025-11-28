#!/usr/bin/env python3
"""
Test script to use the Conflict class and demonstrate functionality.
"""

from parse_conflicts import Conflict, load_conflicts_from_html


def test_conflict_retrieval():
    """Test conflict retrieval functionality."""

    # Load conflicts from HTML
    count = load_conflicts_from_html("plotto-mf.html")
    print(f"Loaded {count} conflicts")

    # Test specific conflict lookup
    test_ids = ["347a", "1a", "364d", "1173a"]

    for conflict_id in test_ids:
        print(f"\n{'='*50}")
        print(f"Testing conflict: {conflict_id}")
        print("=" * 50)

        conflict = Conflict.get_by_id(conflict_id)
        if conflict:
            print(f"Description: {conflict.description}")
            print(
                f"Prelinks ({len(conflict.prelink_numbers)}): {conflict.prelink_numbers}"
            )
            print(
                f"Postlinks ({len(conflict.postlink_numbers)}): {conflict.postlink_numbers}"
            )

            # Get conflict set (main + prelinks + postlinks)
            conflict_set = Conflict.get_conflict_set(conflict_id)
            if conflict_set:
                print(f"\nConflict Set:")
                print(f"  Main: {conflict_set['main'].conflict_id}")
                print(
                    f"  Prelinks: {[c.conflict_id for c in conflict_set['prelinks']]}"
                )
                print(
                    f"  Postlinks: {[c.conflict_id for c in conflict_set['postlinks']]}"
                )

                # Show a few example prelink descriptions
                if conflict_set["prelinks"]:
                    print(f"\nExample prelink descriptions:")
                    for prelink in conflict_set["prelinks"][:3]:
                        print(
                            f"    {prelink.conflict_id}: {prelink.description[:80]}..."
                        )
        else:
            print(f"Conflict {conflict_id} not found!")


if __name__ == "__main__":
    test_conflict_retrieval()
