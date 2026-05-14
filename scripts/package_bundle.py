from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path
from typing import Any

import orjson


def copy_tree_if_exists(source: Path, destination: Path) -> None:
    if not source.exists():
        return
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(source, destination)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("wb") as handle:
        for row in rows:
            handle.write(orjson.dumps(row))
            handle.write(b"\n")


def package_bundle(work_dir: Path, bundle_dir: Path, zip_path: Path | None) -> None:
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    bundle_dir.mkdir(parents=True)

    for child in ["pages", "crops", "llm_input", "preprocess", "validation"]:
        copy_tree_if_exists(work_dir / child, bundle_dir / child)
    (bundle_dir / "llm_output").mkdir(exist_ok=True)
    (bundle_dir / "text").mkdir(exist_ok=True)

    objects: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    pages: list[dict[str, Any]] = []
    extraction_dir = work_dir / "extraction"
    for page_path in sorted(extraction_dir.glob("page-*.final.json")):
        page = json.loads(page_path.read_text())
        page_number = page["page"]
        page_id = page["page_id"]
        shutil.copy2(page_path, bundle_dir / "llm_output" / f"page-{page_number:04d}.json")
        pages.append(
            {
                "id": page_id,
                "document_id": page["document_id"],
                "page_number": page_number,
                "image_path": f"pages/page-{page_number:04d}.png",
                "text_path": f"text/page-{page_number:04d}.md",
                "llm_output_path": f"llm_output/page-{page_number:04d}.json",
            }
        )
        page_text: list[str] = []
        for obj in page["objects"]:
            objects.append(obj)
            if obj.get("type") in {"text", "caption"} and obj.get("text"):
                page_text.append(obj["text"])
        relations.extend(page["relations"])
        (bundle_dir / "text" / f"page-{page_number:04d}.md").write_text(
            "\n\n".join(page_text)
        )

    manifest = {
        "bundle_format": "studybuddy-codex-extraction-v1",
        "source_work_dir": str(work_dir),
        "pages_total": len(pages),
        "objects_total": len(objects),
        "relations_total": len(relations),
    }
    (bundle_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (bundle_dir / "pages.json").write_text(json.dumps({"pages": pages}, indent=2))
    write_jsonl(bundle_dir / "objects.jsonl", objects)
    write_jsonl(bundle_dir / "relations.jsonl", relations)

    if zip_path:
        zip_path.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(bundle_dir.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(bundle_dir))


def main() -> None:
    parser = argparse.ArgumentParser(description="Package final extraction artifacts as a bundle.")
    parser.add_argument("work_dir", type=Path)
    parser.add_argument("bundle_dir", type=Path)
    parser.add_argument("--zip-path", type=Path)
    args = parser.parse_args()

    package_bundle(args.work_dir, args.bundle_dir, args.zip_path)


if __name__ == "__main__":
    main()
