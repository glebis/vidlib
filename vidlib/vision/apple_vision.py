import re
import sys
from pathlib import Path
from vidlib.vision.base import FrameAnalysis, AppleVisionResult

def is_available() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        import Vision
        import Cocoa
        return True
    except ImportError:
        return False

def analyze_frames(frames: list[Path]) -> AppleVisionResult:
    if not frames:
        return AppleVisionResult(frames_analyzed=0, has_text=False, has_faces=False, max_face_count=0, total_unique_text="", frame_analyses=[])
    if not is_available():
        return AppleVisionResult(frames_analyzed=0, has_text=False, has_faces=False, max_face_count=0, total_unique_text="", frame_analyses=[])

    import Vision
    import Cocoa

    analyses = []
    all_text_chunks = set()
    max_faces = 0

    for frame_path in frames:
        ts = _timestamp_from_path(frame_path)
        ns_image = Cocoa.NSImage.alloc().initWithContentsOfFile_(str(frame_path))
        if ns_image is None:
            continue
        ci_image = Cocoa.CIImage.imageWithData_(ns_image.TIFFRepresentation())
        if ci_image is None:
            continue
        handler = Vision.VNImageRequestHandler.alloc().initWithCIImage_options_(ci_image, None)

        # OCR
        ocr_text = ""
        text_request = Vision.VNRecognizeTextRequest.alloc().init()
        text_request.setRecognitionLevel_(1)
        handler.performRequests_error_([text_request], None)
        for obs in text_request.results() or []:
            candidates = obs.topCandidates_(1)
            if candidates:
                line = candidates[0].string()
                ocr_text += line + "\n"
                all_text_chunks.add(line.strip())
        ocr_text = ocr_text.strip()

        # Face detection
        face_request = Vision.VNDetectFaceRectanglesRequest.alloc().init()
        handler2 = Vision.VNImageRequestHandler.alloc().initWithCIImage_options_(ci_image, None)
        handler2.performRequests_error_([face_request], None)
        face_count = len(face_request.results() or [])
        max_faces = max(max_faces, face_count)

        analyses.append(FrameAnalysis(timestamp=ts, path=str(frame_path), ocr_text=ocr_text, face_count=face_count, person_count=face_count))

    unique_text = "\n".join(sorted(all_text_chunks))
    return AppleVisionResult(frames_analyzed=len(analyses), has_text=bool(unique_text.strip()), has_faces=max_faces > 0, max_face_count=max_faces, total_unique_text=unique_text, frame_analyses=analyses)

def _timestamp_from_path(path: Path) -> float:
    m = re.search(r"_(\d+\.?\d*)s\.jpg$", path.name)
    return float(m.group(1)) if m else 0.0
