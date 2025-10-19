#!/usr/bin/env python3
"""
Simple Key-Value Database with B+ Tree Index
Supports SET, GET, and EXIT commands with persistent storage.
"""

import sys
import os


class BPlusTreeNode:
    """Node in a B+ Tree structure for indexing key-value pairs."""

    def __init__(self, is_leaf=True):
        self.is_leaf = is_leaf
        self.keys = []
        self.children = []  # For internal nodes: child nodes; For leaf nodes: file offsets
        self.next = None  # Link to next leaf node for range queries


class BPlusTree:
    """
    B+ Tree implementation for in-memory indexing.
    Stores keys and their corresponding file offsets in data.db.
    """

    def __init__(self, order=4):
        self.root = BPlusTreeNode(is_leaf=True)
        self.order = order  # Maximum number of children per node

    def search(self, key):
        """Search for a key and return its file offset, or None if not found."""
        node = self.root

        # Traverse down to leaf level
        while not node.is_leaf:
            i = 0
            while i < len(node.keys) and key >= node.keys[i]:
                i += 1
            node = node.children[i]

        # Search in leaf node
        for i, k in enumerate(node.keys):
            if k == key:
                return node.children[i]  # Return file offset

        return None

    def insert(self, key, offset):
        """Insert a key with its file offset into the B+ Tree."""
        root = self.root

        # If root is full, split it
        if len(root.keys) >= self.order:
            new_root = BPlusTreeNode(is_leaf=False)
            new_root.children.append(self.root)
            self._split_child(new_root, 0)
            self.root = new_root

        self._insert_non_full(self.root, key, offset)

    def _insert_non_full(self, node, key, offset):
        """Insert into a node that is not full."""
        if node.is_leaf:
            # Find position to insert
            i = 0
            while i < len(node.keys) and key > node.keys[i]:
                i += 1

            # Check if key already exists (update offset for "last write wins")
            if i < len(node.keys) and node.keys[i] == key:
                node.children[i] = offset
            else:
                node.keys.insert(i, key)
                node.children.insert(i, offset)
        else:
            # Find child to insert into
            i = 0
            while i < len(node.keys) and key >= node.keys[i]:
                i += 1

            # If child is full, split it
            if len(node.children[i].keys) >= self.order:
                self._split_child(node, i)
                if key >= node.keys[i]:
                    i += 1

            self._insert_non_full(node.children[i], key, offset)

    def _split_child(self, parent, index):
        """Split a full child node."""
        full_child = parent.children[index]
        mid = len(full_child.keys) // 2

        # Create new node for right half
        new_child = BPlusTreeNode(is_leaf=full_child.is_leaf)

        if full_child.is_leaf:
            # For leaf nodes, split keys and offsets
            new_child.keys = full_child.keys[mid:]
            new_child.children = full_child.children[mid:]
            full_child.keys = full_child.keys[:mid]
            full_child.children = full_child.children[:mid]

            # Link leaf nodes
            new_child.next = full_child.next
            full_child.next = new_child

            # Promote first key of new_child to parent
            parent.keys.insert(index, new_child.keys[0])
        else:
            # For internal nodes
            new_child.keys = full_child.keys[mid + 1:]
            new_child.children = full_child.children[mid + 1:]
            promote_key = full_child.keys[mid]
            full_child.keys = full_child.keys[:mid]
            full_child.children = full_child.children[:mid + 1]

            parent.keys.insert(index, promote_key)

        parent.children.insert(index + 1, new_child)


class KeyValueDB:
    """
    Simple persistent key-value database with append-only storage.
    Uses B+ Tree for in-memory indexing.
    """

    def __init__(self, db_file="data.db"):
        self.db_file = db_file
        self.index = BPlusTree()
        self._load_from_disk()

    def _load_from_disk(self):
        """Replay the log file to rebuild the in-memory index."""
        if not os.path.exists(self.db_file):
            return

        with open(self.db_file, 'r') as f:
            offset = 0
            while True:
                line = f.readline()
                if not line:
                    break

                # Parse the log entry: SET key value
                parts = line.strip().split(' ', 2)
                if len(parts) >= 3 and parts[0] == 'SET':
                    key = parts[1]
                    # Store this offset in the index
                    self.index.insert(key, offset)

                offset = f.tell()

    def set(self, key, value):
        """Set a key-value pair and persist to disk."""
        # Append to log file
        with open(self.db_file, 'a') as f:
            offset = f.tell()
            f.write(f"SET {key} {value}\n")
            f.flush()
            os.fsync(f.fileno())  # Ensure data is written to disk

        # Update in-memory index
        self.index.insert(key, offset)

    def get(self, key):
        """Get the value for a key, or None if not found."""
        offset = self.index.search(key)

        if offset is None:
            return None

        # Read from disk at the stored offset
        with open(self.db_file, 'r') as f:
            f.seek(offset)
            line = f.readline().strip()
            parts = line.split(' ', 2)
            if len(parts) >= 3 and parts[0] == 'SET' and parts[1] == key:
                return parts[2]

        return None


def main():
    """Main CLI loop for the key-value database."""
    db = KeyValueDB()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        parts = line.split(' ', 2)
        command = parts[0].upper()

        if command == 'SET':
            if len(parts) >= 3:
                key = parts[1]
                value = parts[2]
                db.set(key, value)
                print("OK", flush=True)
            else:
                print("ERROR: SET requires key and value", flush=True)

        elif command == 'GET':
            if len(parts) >= 2:
                key = parts[1]
                value = db.get(key)
                if value is not None:
                    print(value, flush=True)
                # If key doesn't exist, print nothing (empty line)
            else:
                print("ERROR: GET requires key", flush=True)

        elif command == 'EXIT':
            break

        else:
            print(f"ERROR: Unknown command {command}", flush=True)


if __name__ == "__main__":
    main()
