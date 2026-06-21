import hashlib
import re

class SimpleTokenizer:
    """A basic regex tokenizer to convert text into token strings for the MVP."""
    def __init__(self):
        # Matches words, punctuation, spaces
        self.pattern = re.compile(r'\w+|[^\w\s]|\s+')

    def tokenize(self, text: str) -> list[str]:
        return self.pattern.findall(text)

class ContextHasher:
    """
    ContextHasher (The Anchoring Eye): Context routing & topological fingerprint hashing.
    Generates content-addressed block fingerprints for zero-copy caching lookup.
    """
    def __init__(self, block_size: int = 16):
        self.block_size = block_size
        self.tokenizer = SimpleTokenizer()

    def tokenize_and_hash(self, text: str) -> tuple[list[str], list[str]]:
        """
        Tokenizes the input text and hashes it block by block.
        Returns:
            tokens: The list of string tokens.
            block_hashes: A list of topological block hashes. Each block hash depends
                         on the current block's content and the previous block's hash.
        """
        tokens = self.tokenizer.tokenize(text)
        num_blocks = (len(tokens) + self.block_size - 1) // self.block_size
        
        block_hashes = []
        prev_hash = ""
        
        for i in range(num_blocks):
            start = i * self.block_size
            end = min(start + self.block_size, len(tokens))
            block_tokens = tokens[start:end]
            
            # Form block content representation
            block_content = "".join(block_tokens)
            
            # Topological chaining: current_hash = SHA256(prev_hash + block_content)
            hasher = hashlib.sha256()
            hasher.update((prev_hash + block_content).encode("utf-8"))
            current_hash = hasher.hexdigest()
            
            block_hashes.append(current_hash)
            prev_hash = current_hash
            
        return tokens, block_hashes

    def find_longest_common_prefix_blocks(self, hashes_a: list[str], hashes_b: list[str]) -> int:
        """
        Finds the number of matching prefix blocks between two hash lists.
        """
        match_count = 0
        min_len = min(len(hashes_a), len(hashes_b))
        for i in range(min_len):
            if hashes_a[i] == hashes_b[i]:
                match_count += 1
            else:
                break
        return match_count

# Class alias for backward-compatibility / architectural names
AnchoringEye = ContextHasher
