"""Compare new public JPG bytes against SAME-WORK saved photo pixels before append.

An unmatched SHA is only a new encoding, not a new photographic cut. Reject
confirmed same-frame recompressions but never delete original data, accept
unrelated works, infer copyright/publisher completeness, or replace a source
without a separate verified upgrade transaction.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
from perceptual_duplicate_audit import scan_image, candidate_relation
from photo_quality_evidence import preferred_pair

# Second, looser same-frame test (2026-12-16 review of 635 copies: srcset
# sizes, mirror watermarks, blurred teasers). The strict test above caught
# 47/60 sampled copies; this one matches all of them, while distinct frames
# of one shoot stayed >= 31 apart.
FRAME_MAX_MEAN_DIFF=3.0
FRAME_MAX_RATIO_DIFF=0.02


def frame_vector(raw):
    from io import BytesIO
    from PIL import Image, ImageOps
    with Image.open(BytesIO(raw)) as src:
        src.load()
        im=ImageOps.exif_transpose(src).convert('L')
    size=(48,72) if im.height>=im.width else (72,48)
    return im.width,im.height,list(im.resize(size).getdata())


def same_frame(a,b):
    (aw,ah,av),(bw,bh,bv)=a,b
    if len(av)!=len(bv) or abs(aw/ah-bw/bh)>=FRAME_MAX_RATIO_DIFF:
        return None
    diff=sum(abs(x-y) for x,y in zip(av,bv))/len(av)
    return diff if diff<FRAME_MAX_MEAN_DIFF else None


class WorkVisualIndex:
    def __init__(self, base, album):
        self.base=Path(base).resolve()
        self.album=album
        self.entries=[]
        self.reference_missing=0
        self.reference_corrupt=0
        self._load()

    def _load(self):
        from PIL import Image
        aid=self.album['id']
        seen=set()
        for row in self.album.get('images',[]):
            rel=row.get('url','')
            digest=row.get('sha256')
            if (not isinstance(rel,str) or
                    not rel.startswith('stored-albums/'+aid+'/') or
                    not isinstance(digest,str) or digest in seen):
                continue
            seen.add(digest)
            path=(self.base/rel).resolve()
            if not path.is_relative_to(self.base) or not path.is_file():
                self.reference_missing+=1
                continue
            try:
                raw=path.read_bytes()
                if hashlib.sha256(raw).hexdigest()!=digest:
                    self.reference_corrupt+=1
                    continue
                scanned=scan_image(raw)
                scanned['frame']=frame_vector(raw)
                # Keep only tiny fingerprint + pathname; full originals may
                # collectively be gigabytes in a public photobook.
                self.entries.append((dict(row),scanned,path))
            except (OSError,ValueError,Image.DecompressionBombError):
                self.reference_corrupt+=1

    def classify(self, raw):
        """Only a very tight pixel match establishes a duplicate existing cut."""
        try:
            candidate=scan_image(raw)
        except (ValueError,OSError):
            # Oversize originals are still allowed by the existing physical
            # decoder; no new runtime failure should block their publication.
            return None
        for row,old_scan,old_path in self.entries:
            relation,distance,diff=candidate_relation(old_scan,candidate)
            if (relation!='perceptually_similar_review' or
                    distance is None or distance>3 or diff is None or diff>2.0):
                continue
            try:
                old_raw=old_path.read_bytes()
            except OSError:
                continue
            upgrade,evidence=preferred_pair(
                old_raw,raw,row['sha256'],
                row.get('watermark_status','unknown'),'unknown')
            if not evidence.get('same_photo_verified'):
                continue
            return {'existing_number':row.get('number'),
                    'existing_sha256':row['sha256'],
                    'new_sha256':candidate['sha256'],
                    'visual_comparison':'strict_same_cut_reencode',
                    'distance':distance,'pixel_difference':diff,
                    'quality_relation':evidence.get('relation'),
                    'needs_replacement_transaction':bool(upgrade)}
        try:
            frame=frame_vector(raw)
        except (ValueError,OSError):
            return None
        for row,old_scan,old_path in self.entries:
            if 'frame' not in old_scan:
                continue
            diff=same_frame(old_scan['frame'],frame)
            if diff is None:
                continue
            larger=frame[0]*frame[1]>1.2*old_scan['frame'][0]*old_scan['frame'][1]
            # Never auto-replace on this looser match: a larger copy is only
            # reported as a candidate for the verified upgrade path.
            return {'existing_number':row.get('number'),
                    'existing_sha256':row['sha256'],
                    'new_sha256':candidate['sha256'],
                    'visual_comparison':'same_frame_thumbnail_match',
                    'distance':None,'pixel_difference':round(diff,3),
                    'quality_relation':'larger_candidate' if larger else 'not_larger',
                    'replacement_review_candidate':larger,
                    'needs_replacement_transaction':False}
        return None

    def remember(self, row, raw):
        """Prevent two different encodings of a newly staged cut in one batch."""
        try:
            scanned=scan_image(raw)
            scanned['frame']=frame_vector(raw)
        except (ValueError,OSError):
            return
        rel=row.get('url','')
        if not isinstance(rel,str):
            return
        path=(self.base/rel).resolve()
        if not path.is_relative_to(self.base):
            return
        self.entries.append((dict(row),scanned,path))
