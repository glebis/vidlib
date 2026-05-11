from vidlib.vision.base import FrameAnalysis

def select_representative_frames(analyses: list[FrameAnalysis], max_frames: int = 8) -> list[FrameAnalysis]:
    if len(analyses) <= max_frames:
        return analyses
    selected_indices: set[int] = set()
    selected_indices.add(0)
    selected_indices.add(len(analyses) - 1)
    text_frames = [(i, a) for i, a in enumerate(analyses) if a.ocr_text.strip()]
    if text_frames:
        best_text = max(text_frames, key=lambda x: len(x[1].ocr_text))
        selected_indices.add(best_text[0])
    face_frames = [(i, a) for i, a in enumerate(analyses) if a.face_count > 0]
    if face_frames:
        best_face = max(face_frames, key=lambda x: x[1].face_count)
        selected_indices.add(best_face[0])
    remaining = max_frames - len(selected_indices)
    if remaining > 0:
        candidates = [i for i in range(len(analyses)) if i not in selected_indices]
        spread = _select_by_spread(candidates, analyses, selected_indices, remaining)
        selected_indices.update(spread)
    result = [analyses[i] for i in sorted(selected_indices)]
    return result[:max_frames]

def _select_by_spread(candidates, analyses, already_selected, count):
    selected = list(already_selected)
    result = []
    for _ in range(count):
        if not candidates:
            break
        best = None
        best_min_dist = -1
        for c in candidates:
            min_dist = min(abs(analyses[c].timestamp - analyses[s].timestamp) for s in selected)
            if min_dist > best_min_dist:
                best_min_dist = min_dist
                best = c
        if best is not None:
            result.append(best)
            selected.append(best)
            candidates.remove(best)
    return result
