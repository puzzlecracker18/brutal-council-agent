"""Input loader, multimodal PNG/JPEG encoder, and automatic domain/mode router."""

from __future__ import annotations

import base64
import mimetypes
import struct
from pathlib import Path

from brutal_council.models import DomainId, ExecutionMode, ImagePayload, ReviewTarget

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
CODE_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java",
    ".sql", ".sh", ".ps1", ".css", ".html", ".yaml", ".yml", ".toml",
}
DOC_EXTENSIONS = {".md", ".txt", ".rst"}

DOMAIN_KEYWORDS: dict[DomainId, tuple[str, ...]] = {
    "code_pr": ("diff --git", "def ", "function ", "import ", "catch (", "try:", "exception", "pr "),
    "software_architecture": ("schema", "redis", "kafka", "microservice", "migration", "latency", "idempotency", "architecture"),
    "ui_ux": ("tailwind", "rounded-", "button", "modal", "sidebar", "contrast", "viewport", "figma", "dashboard", "ui"),
    "product_strategy": ("pricing", "roadmap", "retention", "churn", "mvp", "onboarding", "tam", "competitor"),
    "writing_docs": ("readme", "abstract", "thesis", "essay", "changelog", "guide", "documentation"),
    "growth_hooks": ("headline", "tagline", "hook", "cta", "linkedin", "tweet", "newsletter", "landing page"),
    "video_media": ("frame", "xfade", "ffmpeg", "subtitle", "storyboard", "cut", "voiceover", "thumbnail"),
    "career_decisions": ("resume", "cv", "interview", "offer", "salary", "cover letter", "portfolio"),
    "ai_prompts": ("system prompt", "skill.md", "agent", "llm", "subagent", "sycophancy", "few-shot"),
    "general": (),
}


def _read_image_dimensions(raw: bytes, ext: str) -> tuple[int | None, int | None]:
    """Read pixel width/height from PNG or JPEG headers without external imaging deps."""
    if ext == ".png" and len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", raw[16:24])
        return w, h
    if ext in {".jpg", ".jpeg"} and len(raw) > 4 and raw[:2] == b"\xff\xd8":
        idx = 2
        while idx + 9 < len(raw):
            if raw[idx] != 0xFF:
                break
            marker = raw[idx + 1]
            if marker in {0xC0, 0xC2}:
                h, w = struct.unpack(">HH", raw[idx + 5 : idx + 9])
                return w, h
            if idx + 4 > len(raw):
                break
            seg_len = struct.unpack(">H", raw[idx + 2 : idx + 4])[0]
            idx += 2 + seg_len
    return None, None


def load_image_payload(path: Path) -> ImagePayload:
    """Encode a PNG/JPEG/WEBP screenshot or mockup into an ImagePayload."""
    raw = path.read_bytes()
    ext = path.suffix.lower()
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        mime = "image/png" if ext == ".png" else "image/jpeg"
    w, h = _read_image_dimensions(raw, ext)
    return ImagePayload(
        mime_type=mime,
        base64_data=base64.b64encode(raw).decode("ascii"),
        source_path=str(path),
        width=w,
        height=h,
    )


def summarize_directory(dir_path: Path, max_chars: int = 12000) -> str:
    """Produce a concise architectural tree + key config/README excerpt for directory audits."""
    ignored = {".git", "node_modules", "__pycache__", ".venv", "dist", "build", ".pytest_cache"}
    files: list[str] = []
    for item in sorted(dir_path.rglob("*")):
        if any(part in ignored for part in item.parts):
            continue
        if item.is_file():
            files.append(str(item.relative_to(dir_path)))
            if len(files) >= 120:
                break

    parts = [f"Directory Tree ({dir_path.name}, {len(files)} files shown):\n" + "\n".join(files)]
    for candidate in ("README.md", "pyproject.toml", "package.json"):
        p = dir_path / candidate
        if p.is_file():
            snippet = p.read_text(encoding="utf-8", errors="replace")[:3500]
            parts.append(f"\n--- {candidate} ---\n{snippet}")

    joined = "\n".join(parts)
    return joined[:max_chars]


def infer_domain(
    content: str,
    source_path: Path | None = None,
    has_image: bool = False,
) -> DomainId:
    """Infer the best matching DomainId from file extension and content signals."""
    if has_image:
        return "ui_ux"
    if source_path:
        ext = source_path.suffix.lower()
        name_lower = source_path.name.lower()
        if name_lower == "skill.md" or name_lower.endswith(".agent.md"):
            return "ai_prompts"
        if ext in {".diff", ".patch"}:
            return "code_pr"
        if ext in {".tsx", ".jsx", ".css", ".html"}:
            return "ui_ux"
        if ext in CODE_EXTENSIONS:
            return "code_pr"
        if ext in DOC_EXTENSIONS and ("prompt" in name_lower or "skill" in name_lower):
            return "ai_prompts"
        if ext in DOC_EXTENSIONS:
            # Check content hints before defaulting to writing_docs
            pass

    lower = content.lower()
    best_domain: DomainId = "general"
    best_hits = 0
    for domain_id, keywords in DOMAIN_KEYWORDS.items():
        if not keywords:
            continue
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_domain = domain_id

    if best_hits == 0 and source_path and source_path.suffix.lower() in DOC_EXTENSIONS:
        return "writing_docs"
    return best_domain


def infer_mode(
    requested_mode: str | None,
    candidates: list[str],
    content: str,
) -> ExecutionMode:
    """Resolve ExecutionMode automatically when mode='auto' or None."""
    if requested_mode and requested_mode.upper() in {"FILTER", "AUDIT", "GATE", "PREMORTEM", "REBUILD"}:
        return requested_mode.upper()  # type: ignore[return-value]
    if len(candidates) >= 2:
        return "FILTER"
    lower = content.lower()
    if any(kw in lower for kw in ("pre-mortem", "premortem", "rollout plan", "migration plan")):
        return "PREMORTEM"
    return "AUDIT"


def build_review_target(
    target: str | None = None,
    *,
    mode: str | None = None,
    domain: DomainId | None = None,
    candidates: list[str] | None = None,
    image_path: str | None = None,
    context: str = "",
) -> ReviewTarget:
    """Load target from file, directory, image, raw text, or candidate list."""
    cand_list = [c.strip() for c in (candidates or []) if c.strip()]
    source_path: Path | None = None
    image_payload: ImagePayload | None = None
    content = ""
    title = "Ad-hoc Review Target"

    if image_path:
        img_p = Path(image_path)
        if not img_p.is_file():
            raise FileNotFoundError(f"Image file not found: {image_path}")
        image_payload = load_image_payload(img_p)
        title = f"Visual Audit: {img_p.name}"

    if target:
        possible_path = Path(target)
        if len(target) < 260 and "\n" not in target and possible_path.exists():
            source_path = possible_path
            if possible_path.is_dir():
                title = f"Repository Audit: {possible_path.name}"
                content = summarize_directory(possible_path)
            elif possible_path.suffix.lower() in IMAGE_EXTENSIONS:
                image_payload = load_image_payload(possible_path)
                title = f"Visual Audit: {possible_path.name}"
                content = (
                    f"Image UI/UX artifact at {possible_path.name} "
                    f"({image_payload.width or '?'}x{image_payload.height or '?'} px). "
                    "Inspect visual hierarchy, clutter, contrast, spacing, alignment, and slop patterns."
                )
            else:
                title = possible_path.name
                raw_text = possible_path.read_text(encoding="utf-8", errors="replace")
                content = raw_text[:28000]
                if len(raw_text) > 28000:
                    content += f"\n\n[Truncated at 28,000 chars of {len(raw_text)} total chars]"
        else:
            content = target
            first_line = next((ln.strip() for ln in target.splitlines() if ln.strip()), "")
            title = first_line[:68] if first_line else "Inline Prompt / Spec"

    if cand_list and not content:
        title = f"Candidate Filter ({len(cand_list)} options)"
        content = "\n".join(f"[{idx + 1}] {opt}" for idx, opt in enumerate(cand_list))
    elif cand_list and content:
        content = f"{content}\n\nCandidates:\n" + "\n".join(
            f"[{idx + 1}] {opt}" for idx, opt in enumerate(cand_list)
        )

    if not content and image_payload:
        content = (
            f"Visual review of {Path(image_payload.source_path).name} "
            f"({image_payload.width or '?'}x{image_payload.height or '?'})."
        )

    if not content.strip():
        raise ValueError("Review target is empty. Provide a file path, directory, text, --stdin, or --candidates.")

    resolved_mode = infer_mode(mode, cand_list, content)
    resolved_domain = domain or infer_domain(content, source_path, image_payload is not None)

    return ReviewTarget(
        title=title,
        content=content,
        mode=resolved_mode,
        domain=resolved_domain,
        candidates=cand_list,
        context=context,
        source_path=str(source_path) if source_path else None,
        image=image_payload,
    )
