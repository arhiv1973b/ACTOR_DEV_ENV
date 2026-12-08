import os
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone

EXCLUDE_DIRS = {".git", ".venv_test", "node_modules", ".next", "__pycache__", "secure_logs", "evidence_vault"}
INCLUDE_EXTS = {".json", ".yaml", ".yml", ".md", ".txt", ".py", ".csv", ".dot", ".html", ".sh", ".ps1"}

def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    h = hashlib.sha256()
    try:
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception as exc:
        return f"error:{exc}"

def main():
    root = Path(".")
    artifacts = []
    
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        
        for filename in filenames:
            full_path = Path(dirpath) / filename
            if not full_path.is_file():
                continue
            
            if full_path.suffix.lower() not in INCLUDE_EXTS and "manifest" not in filename.lower() and "evidence" not in filename.lower():
                continue
            
            rel_path = full_path.relative_to(root).as_posix()
            stat = full_path.stat()
            # Skip files larger than 10MB for fast indexing
            if stat.st_size > 10 * 1024 * 1024:
                continue
                
            sha256 = compute_sha256(full_path)
            
            artifact = {
                "artifact_id": f"ART-{hashlib.sha256(rel_path.encode()).hexdigest()[:10]}",
                "original_filename": filename,
                "relative_path": rel_path,
                "byte_size": stat.st_size,
                "sha256_raw_bytes": sha256,
                "modified_at_utc": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                "source_provider": "LOCAL_FILESYSTEM",
                "verification_status": "HASH_COMPUTED" if not sha256.startswith("error:") else "ERROR"
            }
            artifacts.append(artifact)
            
    output_dir = Path("archive-discovery")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    manifest = {
        "protocol_id": "TI-ULA-NEURO-INVESTIGATION-001",
        "case_id": "CASE-MACHERET-1997-2026",
        "phase": "02_ARCHIVE_DISCOVERY_AND_EVIDENCE_CONVERGENCE",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_artifacts": len(artifacts),
        "artifacts": artifacts
    }
    
    out_path = output_dir / "archive_discovery_index.json"
    out_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Successfully generated fast archive discovery index with {len(artifacts)} items at {out_path}")

if __name__ == "__main__":
    main()
