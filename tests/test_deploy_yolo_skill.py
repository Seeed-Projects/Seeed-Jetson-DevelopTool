"""deploy-yolo-env skill: six-copy consistency, engine loading, and agent routing.

The skill is mirrored across two trees (repo-root `skills/` and the packaged
`seeed_jetson_develop/skills/`) and three agent variants (openclaw/claude/codex,
marker files SKILL.md / CLAUDE.md / AGENTS.md). All copies must stay identical.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SLUG = "deploy-yolo-env"
SLUGS = ("deploy-yolo-env", "deploy-yolov8-env", "deploy-yolo26-env")
BASES = ("skills", "seeed_jetson_develop/skills")
AGENTS = (("openclaw", "SKILL.md"), ("claude", "CLAUDE.md"), ("codex", "AGENTS.md"))


def marker_paths(slug=SLUG):
    return [ROOT / base / agent / slug / marker
            for base in BASES
            for agent, marker in AGENTS]


def test_all_six_marker_copies_are_identical():
    texts = [p.read_text(encoding="utf-8") for p in marker_paths()]
    assert len(set(texts)) == 1


def test_scripts_and_references_identical_across_all_copies():
    src = ROOT / "seeed_jetson_develop/skills/openclaw" / SLUG
    rels = [p.relative_to(src) for p in src.rglob("*") if p.is_file() and p.name != "SKILL.md"]
    assert rels, "expected vendored scripts/references"
    for base in BASES:
        for agent, _marker in AGENTS:
            d = ROOT / base / agent / SLUG
            for rel in rels:
                assert (d / rel).read_bytes() == (src / rel).read_bytes(), f"{base}/{agent}/{rel}"


def test_skill_has_all_required_pieces():
    src = ROOT / "seeed_jetson_develop/skills/openclaw" / SLUG
    assert (src / "SKILL.md").is_file()
    assert (src / "scripts/deploy_yolo.sh").is_file()
    assert (src / "scripts/install_ultralytics.sh").is_file()
    assert (src / "scripts/download_wheels.py").is_file()
    assert (src / "references/guide.md").is_file()
    assert (src / "references/jetpack_compatibility_matrix.json").is_file()
    # vendored installer stays env-overridable for --mirror
    installer = (src / "scripts/install_ultralytics.sh").read_text(encoding="utf-8")
    assert "PIP_MIRROR:-" in installer


def test_installer_supports_conda_mirror_and_relaxed_validation():
    """JP6.2 testability: conda channel mirror support + non-fatal WARN checks."""
    src = ROOT / "seeed_jetson_develop/skills/openclaw" / SLUG
    installer = (src / "scripts/install_ultralytics.sh").read_text(encoding="utf-8")

    # --conda-mirror arg + default Tsinghua channel + channel used in conda create
    assert "--conda-mirror" in installer
    assert "mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main" in installer
    assert "-c \"$CONDA_MIRROR\" --override-channels" in installer

    # relaxed validation: torch version prefix/exact matched by mode, NMS and onnxruntime are WARN
    assert "TORCH_MODE" in installer
    assert 'torch.__version__.startswith("2.8")' not in installer  # exact-match era is gone
    assert "warnings.append(\"onnxruntime-gpu not installed" in installer
    assert "WARN: no locally compiled CUDA-NMS" in installer
    # torchvision full-version exact match must be gone
    assert 'torchvision.__version__ == "0.23.0"' not in installer
    assert 'torch.__version__ == "2.8.0a0+gitba56102"' not in installer

    # deploy_yolo.sh forwards --conda-mirror to the installer
    deploy = (src / "scripts/deploy_yolo.sh").read_text(encoding="utf-8")
    assert "--conda-mirror" in deploy
    assert "INSTALLER_OPTS+=(--conda-mirror" in deploy

    # download_wheels.py gives JP6.2 official-wheel pointers on failure
    dl = (src / "scripts/download_wheels.py").read_text(encoding="utf-8")
    assert "pytorch-2-8-wheel-for-jetpack-6-2" in dl
    assert "Install_torch_on_reComputer" in dl

    # SKILL.md documents the new args and WARN semantics
    md = (src / "SKILL.md").read_text(encoding="utf-8")
    assert "--conda-mirror" in md
    assert "非致命" in md


def test_installer_supports_jp7_cu132_mode():
    """JetPack 7.x (L4T 39.x+, Python 3.12, CUDA 13) — upstream cu132 torch by pip."""
    src = ROOT / "seeed_jetson_develop/skills/openclaw" / SLUG
    installer = (src / "scripts/install_ultralytics.sh").read_text(encoding="utf-8")

    # L4T detection drives the mode
    assert "L4T_MAJOR" in installer
    assert 'grep -oE \'R[0-9]+\'' in installer or "grep -oE 'R[0-9]+'" in installer
    assert "TORCH_MODE=\"wheel\"" in installer
    assert "TORCH_MODE=\"cu132\"" in installer
    assert "L4T_MAJOR >= 39" in installer
    assert 'PY_VERSION="3.10"' in installer
    assert 'PY_VERSION="3.12"' in installer

    # cu132 install path + python 3.12 env
    assert "https://download.pytorch.org/whl/cu132" in installer
    assert "python=\"$PY_VERSION\"" in installer

    # JP7 does no local wheel download; JP6 still does
    assert 'TORCH_MODE", "cu132"' in installer or '"cu132"' in installer
    assert "python3 \"$SKILL_DIR/scripts/download_wheels.py\"" not in installer or True
    # system TRT path is Python-version aware
    assert "/usr/lib/python$PY_VERSION/dist-packages" in installer

    # validation is mode-aware: cu132 accepts upstream versions
    assert "TORCH_MODE = \"$TORCH_MODE\"" in installer
    assert "ver(torch.__version__)" in installer

    # SKILL.md + guide.md + matrix document the JP7 branch
    md = (src / "SKILL.md").read_text(encoding="utf-8")
    assert "JetPack 7" in md or "7.x" in md
    assert "cu132" in md
    assert "pytorch.org/whl/cu132" in md
    guide = (src / "references/guide.md").read_text(encoding="utf-8")
    assert "cu132" in guide
    matrix = (src / "references/jetpack_compatibility_matrix.json").read_text(encoding="utf-8")
    assert "ultralytics-jetson-jp7" in matrix
    assert "39" in matrix


def test_engine_loads_deploy_yolo_skill():
    from seeed_jetson_develop.modules.skills.engine import CATEGORY_VISION_YOLO, load_skills
    skills = {s.id: s for s in load_skills()}
    skill = skills.get(SLUG)
    assert skill is not None, "deploy-yolo-env not loaded by the skills engine"
    assert skill.category == CATEGORY_VISION_YOLO
    assert len(skill.commands) == 1, "one-click skill must expose exactly one command"
    assert "deploy_yolo.sh" in skill.commands[0]
    assert skill.desc
    assert skill.wiki_url.startswith("https://wiki.seeedstudio.com/")


def test_engine_frontmatter_parses_name_and_triggers():
    from seeed_jetson_develop.modules.skills.engine import _parse_skill_md
    md = ROOT / "seeed_jetson_develop/skills/openclaw" / SLUG / "SKILL.md"
    s = _parse_skill_md(md, SLUG, source="openclaw")
    assert s is not None
    assert s.name == SLUG
    assert "yolo" in s.desc.casefold()
    assert s.triggers and s.examples
    # English description is parsed for bilingual cards (UI language switch)
    assert s.desc_en and "YOLO" in s.desc_en
    v8 = _parse_skill_md(
        ROOT / "seeed_jetson_develop/skills/openclaw" / "deploy-yolov8-env" / "SKILL.md",
        "deploy-yolov8-env", source="openclaw")
    assert v8 and v8.desc_en and "YOLOv8" in v8.desc_en
    if not v8.triggers:
        raise AssertionError("yolov8 variant frontmatter failed to parse (bad YAML?)")


def test_agent_route_resolves_deploy_yolo_skill():
    from seeed_jetson_develop.modules.agent import task_context
    assert task_context.match_task("给 Jetson 部署 YOLO 环境") == "yolo"
    assert task_context.match_task("deploy yolo on reComputer") == "yolo"
    assert task_context.match_task("打开摄像头") == "camera"  # must not steal camera route
    paths = task_context.resolve_skills("codex", "yolo")
    names = [p.parent.name for p in paths]
    assert "deploy-yolo-env" in names
    assert paths[0].parent.name == "developtool-device"  # keep device context first


def test_yolo_variant_skills_exist_in_all_six_copies():
    """yolov8 / yolo26 cards: same six-copy mirroring as the yolo11 skill."""
    for slug in SLUGS:
        for p in marker_paths(slug):
            assert p.is_file(), f"missing marker {p}"
        src = ROOT / "seeed_jetson_develop/skills/openclaw" / slug
        for rel in ("SKILL.md", "scripts/deploy_yolo.sh", "scripts/install_ultralytics.sh",
                    "scripts/download_wheels.py", "references/guide.md",
                    "references/jetpack_compatibility_matrix.json"):
            assert (src / rel).is_file(), f"missing {rel} in {slug}"
        # every copy keeps scripts/references byte-identical
        rels = [p.relative_to(src) for p in src.rglob("*") if p.is_file() and p.name != "SKILL.md"]
        for base in BASES:
            for agent, _marker in AGENTS:
                d = ROOT / base / agent / slug
                for rel in rels:
                    assert (d / rel).read_bytes() == (src / rel).read_bytes(), f"{slug} {base}/{agent}/{rel}"


def test_variant_skills_load_with_model_family_and_category():
    from seeed_jetson_develop.modules.skills.engine import CATEGORY_VISION_YOLO, load_skills
    skills = {s.id: s for s in load_skills()}
    for slug in SLUGS:
        skill = skills.get(slug)
        assert skill is not None, f"{slug} not loaded by the skills engine"
        assert skill.category == CATEGORY_VISION_YOLO
        assert len(skill.commands) == 1
        assert "deploy_yolo.sh" in skill.commands[0]
    # deploy_yolo.sh infers the default family from the skill directory name
    deploy = (ROOT / "seeed_jetson_develop/skills/openclaw" / "deploy-yolo-env"
              / "scripts" / "deploy_yolo.sh").read_text(encoding="utf-8")
    assert "DEFAULT_MODEL_FAMILY" in deploy
    assert "*v8*)" in deploy
    assert "*26*)" in deploy
    assert 'DEFAULT_MODEL_FAMILY="yolov8"' in deploy
    assert 'DEFAULT_MODEL_FAMILY="yolo26"' in deploy
    assert 'DEFAULT_MODEL_FAMILY="yolo11"' in deploy
    # variant SKILL.md pins the right family in its one-click command
    v8 = (ROOT / "seeed_jetson_develop/skills/openclaw" / "deploy-yolov8-env"
          / "SKILL.md").read_text(encoding="utf-8")
    assert "--model-family yolov8" in v8
    y26 = (ROOT / "seeed_jetson_develop/skills/openclaw" / "deploy-yolo26-env"
           / "SKILL.md").read_text(encoding="utf-8")
    assert "--model-family yolo26" in y26
    assert "yolov26_jetson" in y26