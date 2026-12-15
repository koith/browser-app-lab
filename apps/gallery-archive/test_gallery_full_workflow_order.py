#!/usr/bin/env python3
"""Regression: reverse SHA checkpoint commits before independent network work.

The previous workflow called source_alias_search before saving the reverse
cursor. A slow name/source lookup could discard hundreds of completed image
searches and trigger expensive duplicate calls on the next scheduled run.
"""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
workflow=(ROOT/'.github/workflows/gallery-full-missing-public-collection.yml').read_text()

stages={
    'reverse': workflow.index('      - name: Search ALL owned photo SHAs'),
    'checkpoint': workflow.index('      - name: Persist reverse-search progress before ANY downstream network research'),
    'sources': workflow.index('      - name: Discover edition-specific public source pages'),
    'frontier_readback': workflow.index('ADAPTIVE_SOURCE_FRONTIER_PERSISTED_AND_READBACK'),
    'collect': workflow.index('      - name: Acquire every registered work'),
}
assert stages['reverse'] < stages['checkpoint'] < stages['sources'] < stages['frontier_readback'] < stages['collect'], stages
assert 'ALL_OWNER_PHOTO_REVERSE_CURSOR_PERSISTED_AND_READBACK' in workflow
assert 'SOURCE_ALIAS_SEARCH_UNAVAILABLE' in workflow
assert 'timeout 540s python apps/gallery-archive/source_alias_search.py' in workflow
assert 'source_alias_status' in workflow
assert '--frontier-out' in workflow
assert 'cmp "$STAGE/frontier-next.json" "$STAGE/frontier-readback.json"' in workflow
assert 'FULL_COLLECTION_NEW_PHOTO_COMMIT' not in workflow
assert 'FULL_COLLECTION_METADATA_OR_CHECKPOINT_COMMIT' in workflow
assert 'git diff --cached --quiet -- "apps/$MODEL-gallery/stored-albums/"' in workflow
assert 'FULL_COLLECTION_PHYSICAL_FILE_COMMIT' in workflow
assert 'continue_until_exhausted:' in workflow
print('GALLERY_REVERSE_PROGRESS_DURABLE_BEFORE_OPTIONAL_ALIAS_AND_COLLECTION_PASS',stages)
