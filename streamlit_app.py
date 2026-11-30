"""Streamlit UI for the AI Skincare Ingredient Checker."""
import streamlit as st

from app import openbeautyfacts
from app.config import DISCLAIMER, settings
from app.models import Profile
from app.pipeline import Checker
from app.routine import DAYS, RoutineProduct
from app.vision import OCR_BACKEND, VISION_BACKEND

st.set_page_config(page_title="Skincare Ingredient Checker", page_icon="🧴", layout="wide")


@st.cache_resource(show_spinner="Loading ingredient database...")
def get_checker() -> Checker:
    return Checker()


checker = get_checker()
ss = st.session_state
ss.setdefault("llm_calls", 0)
ss.setdefault("routine_products", [])


# ---------- LLM budget (protects your API key on a public deployment) ----------
def llm_ok() -> bool:
    return checker.explainer.available and ss.llm_calls < settings.max_llm_calls_per_session


def spend(n: int = 1) -> None:
    ss.llm_calls += n


# ---------- sidebar profile ----------
with st.sidebar:
    st.header("Your skin profile")
    skin = st.selectbox("Skin type", ["normal", "dry", "oily", "combination", "sensitive"])
    conds = st.multiselect("Conditions", ["eczema", "rosacea", "acne", "pregnant"],
                           help="'pregnant' also covers breastfeeding.")
    allergies = st.text_input("Declared allergies (comma separated)", placeholder="e.g. linalool, fragrance, salicylic acid")
    profile = Profile(skin, conds, [a.strip() for a in allergies.split(",") if a.strip()])
    st.divider()
    st.caption(f"AI explanations: {'on' if checker.explainer.available else 'off (no API key)'}")
    if checker.explainer.available:
        st.caption(f"AI calls this session: {ss.llm_calls}/{settings.max_llm_calls_per_session}")
    st.caption("Your profile stays in this browser session and is not stored.")

st.title("🧴 AI Skincare Ingredient Checker")
st.warning(DISCLAIMER)


# ---------- label input widget ----------
def _read_photo(key: str) -> None:
    f = ss.get(f"{key}_file")
    if f is None:
        ss[f"{key}_msg"] = "Upload a photo first."
        return
    backend = ss.get(f"{key}_backend", VISION_BACKEND)
    if backend == VISION_BACKEND:
        if not llm_ok():
            ss[f"{key}_msg"] = "AI call limit reached for this session. Use OCR or paste the text."
            return
        spend()
    try:
        res = checker.reader.read(f.getvalue(), backend)
        ss[f"{key}_text"] = res.text
        ss[f"{key}_msg"] = res.note or f"Read with {res.backend}. Please check the text for mistakes."
    except Exception as e:  # noqa: BLE001
        ss[f"{key}_msg"] = f"Could not read the photo: {e}"


def _lookup(key: str) -> None:
    try:
        p = openbeautyfacts.lookup(ss.get(f"{key}_barcode", ""))
    except Exception as e:  # noqa: BLE001
        ss[f"{key}_msg"] = f"Lookup failed: {e}"
        return
    if not p or not p["ingredients_text"]:
        ss[f"{key}_msg"] = "No ingredients found for that barcode on Open Beauty Facts."
        return
    ss[f"{key}_text"] = p["ingredients_text"]
    ss[f"{key}_msg"] = f"Found: {p['brand']} {p['name']} (Open Beauty Facts is crowdsourced; verify against the pack)."


def label_input(key: str) -> str:
    mode = st.radio("Input", ["Paste text", "Photo", "Barcode"], horizontal=True, key=f"{key}_mode")
    if mode == "Photo":
        st.file_uploader("Label photo (close-up of the ingredient list)", type=["jpg", "jpeg", "png", "webp"], key=f"{key}_file")
        backends = checker.reader.available_backends()
        if backends:
            st.selectbox("Reader", backends, key=f"{key}_backend")
            st.button("Read label", key=f"{key}_read", on_click=_read_photo, args=(key,))
        else:
            st.info("No photo reader available: set ANTHROPIC_API_KEY or install Tesseract. You can still paste text.")
    elif mode == "Barcode":
        st.text_input("Barcode (EAN/UPC)", key=f"{key}_barcode")
        st.button("Look up", key=f"{key}_lookup", on_click=_lookup, args=(key,))
    ss.setdefault(f"{key}_text", "")
    st.text_area("Ingredients (edit if the reader made mistakes)", key=f"{key}_text", height=140)
    if ss.get(f"{key}_msg"):
        st.caption(ss[f"{key}_msg"])
    return ss[f"{key}_text"]


# ---------- report rendering ----------
BADGE = {"high": ("Matches your allergy", st.error), "caution": ("May irritate / caution", st.warning), "info": ("Heads-up", st.info)}


def source_links(source_ids) -> str:
    out = []
    for s in source_ids:
        src = checker.kb.sources.get(s, {})
        title = src.get("title", s)
        out.append(f"[{title}]({src['url']})" if src.get("url") else title)
    return "; ".join(out)


def render_flags(flags) -> None:
    if not flags:
        st.success("No flags raised for this label with the current rules and your profile. That is not a guarantee of safety.")
    for f in flags:
        label, box = BADGE[f.severity]
        box(f"**{label}: {f.title}** — {', '.join(f.items)}\n\n{f.explanation or f.message}\n\n*Source:* {source_links(f.source_ids)}")


def render_report(rep) -> None:
    c1, c2, c3 = st.columns(3)
    c1.metric("Ingredients read", len(rep.items))
    c2.metric("Matched to database", len(rep.items) - len(rep.unmatched))
    c3.metric("Flags", len(rep.flags))
    render_flags(rep.flags)
    if rep.unmatched:
        st.caption("Not recognised (not checked by any rule): " + ", ".join(i.raw for i in rep.unmatched))
    with st.expander("How each ingredient was matched"):
        st.dataframe([{"label text": i.raw, "matched to": i.inci or "-", "method": i.method,
                       "score": round(i.score), "may-contain list": i.optional} for i in rep.items], width="stretch")
    st.caption(rep.disclaimer)


tab_check, tab_compare, tab_routine, tab_ask, tab_about = st.tabs(
    ["Check a product", "Compare two", "Weekly routine", "Ask a question", "Sources & data"])

with tab_check:
    text = label_input("chk")
    if st.button("Analyze", type="primary", key="chk_go"):
        use = llm_ok()
        if use:
            spend()
        rep = checker.analyze(text, profile, explain=use)
        if not rep.items:
            st.error("No ingredients found. Paste or read an ingredient list first.")
        else:
            render_report(rep)

with tab_compare:
    ca, cb = st.columns(2)
    with ca:
        st.subheader("Product A")
        ta = label_input("cmpA")
    with cb:
        st.subheader("Product B")
        tb = label_input("cmpB")
    if st.button("Compare", type="primary", key="cmp_go"):
        use = llm_ok()
        if use:
            spend()
        cmp = checker.compare(ta, tb, profile, explain=use)
        st.subheader("Layering conflicts between the two products")
        render_flags(cmp.cross_flags)
        d1, d2, d3 = st.columns(3)
        d1.markdown("**Only in A**\n\n" + (", ".join(cmp.only_a) or "-"))
        d2.markdown("**Shared**\n\n" + (", ".join(cmp.shared) or "-"))
        d3.markdown("**Only in B**\n\n" + (", ".join(cmp.only_b) or "-"))
        with st.expander("Flags for each product on its own"):
            e1, e2 = st.columns(2)
            with e1:
                st.markdown("**Product A**")
                render_flags(cmp.a.flags)
            with e2:
                st.markdown("**Product B**")
                render_flags(cmp.b.flags)
        st.caption(cmp.disclaimer)

with tab_routine:
    st.write("Add the products you use, then build a week that keeps flagged pairs apart.")

    def _add_product() -> None:
        ids = checker.product_ids(ss.get("rt_new_text", ""))
        name = (ss.get("rt_name") or "").strip() or f"Product {len(ss.routine_products) + 1}"
        if not ids:
            ss["rt_msg"] = "No recognised ingredients in that text."
            return
        ss.routine_products.append({"name": name, "ids": ids, "per_week": int(ss.rt_freq), "slot": ss.rt_slot})
        ss["rt_new_text"], ss["rt_name"], ss["rt_msg"] = "", "", f"Added {name}."

    n1, n2, n3 = st.columns([2, 1, 1])
    n1.text_input("Product name", key="rt_name")
    n2.number_input("Times per week", 1, 7, 3, key="rt_freq")
    n3.selectbox("Time of day", ["auto", "AM", "PM"], key="rt_slot")
    label_input("rt_new")
    st.button("Add product", on_click=_add_product, key="rt_add")
    if ss.get("rt_msg"):
        st.caption(ss["rt_msg"])

    for idx, p in enumerate(list(ss.routine_products)):
        r1, r2 = st.columns([6, 1])
        r1.write(f"**{p['name']}**: {p['per_week']}x/week, {p['slot']} ({len(p['ids'])} recognised ingredients)")
        if r2.button("Remove", key=f"rt_rm_{idx}"):
            ss.routine_products.pop(idx)
            st.rerun()

    sep = st.checkbox("Keep flagged products on separate days (stricter)", value=True)
    if st.button("Build my week", type="primary", disabled=len(ss.routine_products) < 1, key="rt_go"):
        plan = checker.plan_routine([RoutineProduct(**p) for p in ss.routine_products], separate_days=sep)
        if plan.ok:
            st.success(f"Schedule built ({plan.mode}).")
            st.dataframe([{"Day": d, "AM": ", ".join(plan.schedule[d]["AM"]) or "-", "PM": ", ".join(plan.schedule[d]["PM"]) or "-"}
                          for d in DAYS], width="stretch", hide_index=True)
        else:
            st.error("Could not build a schedule that keeps flagged pairs apart.")
        for n in plan.notes:
            st.warning(n)
        for a, b, fl in plan.conflicts:
            st.markdown(f"**{a} + {b}**")
            for f in fl:
                st.caption(f"{f.title}: {f.message} (Source: {source_links(f.source_ids)})")
        st.caption(DISCLAIMER)

with tab_ask:
    q = st.text_input("Ask about an ingredient or combination", placeholder="Can I use retinol with glycolic acid?")
    if st.button("Ask", key="ask_go") and q:
        use = llm_ok()
        if use:
            spend()
        answer, hits = checker.explainer.ask(q, profile, use_llm=use)
        if answer:
            st.write(answer)
        elif not hits:
            st.info("No relevant sourced notes found for that question.")
        else:
            st.info("AI answers are off, so here are the most relevant sourced notes:")
        for chunk, score in hits:
            with st.expander(f"{chunk.title} ({chunk.id})"):
                st.write(chunk.text)
                st.caption("Source: " + source_links([chunk.source]))
        st.caption(DISCLAIMER)

with tab_about:
    st.subheader("How it works")
    st.markdown("Photo → transcription → split → normalise to canonical names → **rules decide flags** → "
                "notes retrieved for each flag → plain-language explanation. Every flag carries a source; flags without one are dropped.")
    errs = checker.kb.validate()
    st.write(f"Database: **{len(checker.kb.ingredients)}** ingredients, **{len(checker.kb.rules)}** rules, **{len(checker.rag.chunks)}** retrievable notes.")
    if errs:
        st.error("Data problems:\n\n" + "\n".join(errs))
    st.subheader("Sources")
    st.caption("Sources marked 'not yet reviewed' are starter references: open each page and confirm the exact claim before relying on it.")
    st.dataframe([{"id": k, "title": v["title"], "publisher": v["publisher"], "url": v["url"] or "-",
                   "reviewed": "yes" if v.get("reviewed") else "not yet"} for k, v in checker.kb.sources.items()],
                 width="stretch", hide_index=True)
    st.caption("Open Beauty Facts data is crowdsourced and may contain errors.")
