"""Pure backend-selection helpers and the hallucination-filter normalization.

These don't need a constructed AudioWriter (which would load a Whisper model) —
the module functions are free, and the methods only touch a handful of
attributes, so we build a bare instance with ``__new__`` and set them by hand.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from services import audio_writer as aw
from services.audio_writer import AudioWriter, WHISPER_HALLUCINATIONS


def _bare_writer() -> AudioWriter:
    return AudioWriter.__new__(AudioWriter)


# ---------- module-level helpers ----------

def test_model_key_for_backend():
    assert aw._model_key_for_backend("openai") == "MODEL_OPENAI"
    assert aw._model_key_for_backend("local") == "MODEL_LOCAL"


@pytest.mark.parametrize(
    "model,expected",
    [
        ("large-v3", "local"),
        ("tiny", "local"),
        ("whisper-1", "openai"),
        ("gpt-4o-mini-transcribe", "openai"),
        ("whisper-large-v3-turbo", "groq"),
        ("gemini-3.5-transcribe", "gemini"),
        ("definitely-not-a-model", None),
    ],
)
def test_backend_for_model(model, expected):
    assert aw._backend_for_model(model) == expected


# ---------- credential / priority logic ----------

def test_backend_has_creds():
    w = _bare_writer()
    w.client = object()
    w.groq_client = None
    w.gemini_api_key = None
    assert w._backend_has_creds("local") is True
    assert w._backend_has_creds("openai") is True
    assert w._backend_has_creds("groq") is False
    assert w._backend_has_creds("gemini") is False
    assert w._backend_has_creds("bogus") is False
    w.gemini_api_key = "gm-key"
    assert w._backend_has_creds("gemini") is True


def test_pick_initial_backend_skips_credless_entries():
    w = _bare_writer()
    w.client = None
    w.groq_client = object()
    w.config = SimpleNamespace(backend_priority=["openai", "groq", "local"])
    assert w._pick_initial_backend() == "groq"


def test_pick_initial_backend_falls_back_to_local():
    w = _bare_writer()
    w.client = None
    w.groq_client = None
    w.config = SimpleNamespace(backend_priority=["openai", "groq"])
    assert w._pick_initial_backend() == "local"


def test_cloud_fallback_order_appends_other_cloud_when_it_has_creds():
    w = _bare_writer()
    w.transcription_backend = "openai"
    w.client = object()
    w.groq_client = object()
    w.gemini_api_key = None
    assert w._cloud_fallback_order() == ["openai", "groq"]


def test_cloud_fallback_order_includes_every_credentialed_cloud():
    w = _bare_writer()
    w.transcription_backend = "gemini"
    w.client = object()
    w.groq_client = None
    w.gemini_api_key = "gm-key"
    # Active backend first, then the rest in CLOUD_BACKENDS order.
    assert w._cloud_fallback_order() == ["gemini", "openai"]


def test_cloud_fallback_order_is_empty_for_local():
    w = _bare_writer()
    w.transcription_backend = "local"
    assert w._cloud_fallback_order() == []


# ---------- hallucination filter ----------

@pytest.mark.parametrize(
    "raw",
    ["Thank you.", "  thanks for watching!!! ", "Субтитры…", "СПАСИБО ЗА ПРОСМОТР"],
)
def test_known_hallucinations_normalize_into_the_filter_set(raw):
    # Mirrors the inline normalization in streaming_transcribe: lowercase and
    # strip trailing sentence punctuation before the membership check.
    normalized = raw.strip().lower().rstrip(".!?…").strip()
    assert normalized in WHISPER_HALLUCINATIONS


def test_real_speech_is_not_filtered():
    normalized = "let's ship this on friday".rstrip(".!?…")
    assert normalized not in WHISPER_HALLUCINATIONS


# ---------- cross-segment overlap dedup ----------

def test_overlap_join_dedups_two_week_boundary():
    # The real report: "две недели" fell on a 20s seam and got re-transcribed at
    # the head of the next segment. The previous segment's copy is kept; the
    # incoming duplicate (and its bridging punctuation) is dropped.
    segments = [
        "...у него на это было две недели.",
        "Две недели, и, соответственно, он должен был сделать выводы.",
    ]
    joined = aw._dedup_overlap_join(segments)
    assert joined == (
        "...у него на это было две недели. "
        "и, соответственно, он должен был сделать выводы."
    )
    assert joined.lower().count("две недели") == 1


def test_overlap_join_leaves_non_overlapping_segments_intact():
    segments = ["Hello there.", "General Kenobi."]
    assert aw._dedup_overlap_join(segments) == "Hello there. General Kenobi."


def test_overlap_join_matches_across_punctuation_and_case():
    # Whisper re-transcribes the same audio with different casing/punctuation at
    # the seam; the normalized word match still lines them up.
    segments = ["we finished the report", "The report was sent to the client"]
    assert aw._dedup_overlap_join(segments) == "we finished the report was sent to the client"


def test_overlap_join_drops_segment_that_is_entirely_overlap():
    segments = ["the quick brown fox", "quick brown fox"]
    assert aw._dedup_overlap_join(segments) == "the quick brown fox"


def test_overlap_join_multi_word_run_prefers_longest():
    segments = ["a b c d e", "d e f g"]  # 2-word overlap "d e"
    assert aw._dedup_overlap_join(segments) == "a b c d e f g"


def test_overlap_join_handles_empty_and_single():
    assert aw._dedup_overlap_join([]) == ""
    assert aw._dedup_overlap_join(["  "]) == ""
    assert aw._dedup_overlap_join(["only one"]) == "only one"
    assert aw._dedup_overlap_join(["", "second"]) == "second"


def test_overlap_word_count_reports_run_and_cut():
    prev = "было две недели."
    nxt = "Две недели, и дальше"
    k, cut = aw._overlap_word_count(prev, nxt)
    assert k == 2
    assert nxt[cut:] == ", и дальше"


# ---------- fuzzy seam dedup (Whisper re-transcribes the overlap differently) ----------

def test_overlap_join_dedups_fuzzy_seam_with_inserted_and_substituted_words():
    # The reported case: same audio, different transcription on each side of the
    # seam — an inserted leading "А" and "он" -> "она". Exact matching missed it;
    # fuzzy alignment anchors on the shared "…что … делает" and drops the
    # re-transcribed head. The previous segment's copy (with "он") is kept.
    segments = [
        "...потому что непонятно пока, что он делает.",
        "А что она делает?",
    ]
    joined = aw._dedup_overlap_join(segments)
    assert joined == "...потому что непонятно пока, что он делает."
    assert joined.lower().count("делает") == 1


def test_overlap_join_keeps_coincidental_midtail_word_match():
    # "is" matches near (not at) prev's end; this is genuine new speech, not a
    # seam re-transcription. The reach guard must reject it so nothing is eaten.
    segments = ["the meeting is on Friday", "the report is ready"]
    assert aw._dedup_overlap_join(segments) == "the meeting is on Friday the report is ready"


def test_overlap_join_keeps_lone_leading_stopword_overlap():
    # Only a single short function word coincides at the seam and it doesn't
    # reach prev's end — must not trigger a cut.
    segments = ["we shipped the feature", "and the team celebrated"]
    assert aw._dedup_overlap_join(segments) == "we shipped the feature and the team celebrated"


def test_overlap_join_dedups_with_inserted_filler_only():
    # Overlap re-transcribed verbatim but with an inserted leading filler word;
    # head-slack lets the alignment start past it.
    segments = ["let's finish the report", "So the report is done"]
    assert aw._dedup_overlap_join(segments) == "let's finish the report is done"


# ---------- mangled final word at the seam ----------

def test_overlap_join_dedups_mangled_final_word():
    # Straight from the log (2026-07-15 12:40): a 2.3s finalizing tail whose
    # whole text is the overlap's last word, re-transcribed "сервера" ->
    # "Сервиса". Word-level difflib saw zero matching blocks, so the anchor never
    # formed and "Сервиса." was appended as if it were new speech.
    segments = [
        "Это будет часть кода или будем подгружать с внешнего сервера?",
        "Сервиса.",
    ]
    assert aw._dedup_overlap_join(segments) == (
        "Это будет часть кода или будем подгружать с внешнего сервера?"
    )


def test_overlap_join_dedups_mangled_final_word_keeping_new_speech():
    # Same mangling, but the tail carries real speech after the overlap word:
    # only the re-transcribed word is dropped, the rest survives.
    segments = ["будем подгружать с внешнего сервера", "сервиса и базы данных"]
    assert aw._dedup_overlap_join(segments) == (
        "будем подгружать с внешнего сервера и базы данных"
    )


def test_overlap_join_dedups_when_final_word_and_neighbour_both_mangled():
    # The fuzzy chance is spent on prev's final word only; the mangled word
    # before it stays unmatched. MATCH_FRAC (0.5) still accepts the run.
    segments = ["поднять модуль по проверке лицензий", "лицензии и ключей"]
    assert aw._dedup_overlap_join(segments) == "поднять модуль по проверке лицензий и ключей"


def test_overlap_join_keeps_short_lookalike_final_word():
    # Below MIN_LEN the fuzzy chance is not offered: "код"/"кот" stay distinct,
    # so genuine new speech is not eaten.
    segments = ["он смотрит на код", "кот сидит рядом"]
    assert aw._dedup_overlap_join(segments) == "он смотрит на код кот сидит рядом"


def test_overlap_join_keeps_distant_lookalike_final_word():
    # Shares a prefix but diverges hard — JaroWinkler (77) rejects it.
    segments = ["мы перенесли это на сервера", "северный офис переехал"]
    assert aw._dedup_overlap_join(segments) == "мы перенесли это на сервера северный офис переехал"


def test_overlap_join_lone_fuzzy_hit_may_not_eat_the_word_ahead_of_it():
    # From the log: prev ends "А здесь нужно", nxt starts "подсвечивать нужный".
    # "нужно"~"нужный" (ratio 73) anchors on nxt's SECOND word with no exact word
    # corroborating the seam, so cutting to it would swallow "подсвечивать" —
    # genuine speech. Uncorroborated, the fuzzy hit may only drop itself.
    segments = [
        "то есть к нужному блоку, который соответствует секунде. А здесь нужно",
        "подсвечивать нужный набор строк, причем делать это на блоке перевода.",
    ]
    assert "подсвечивать" in aw._dedup_overlap_join(segments)


def test_overlap_join_fuzzy_hit_with_exact_corroboration_still_cuts_run():
    # Same shape, but exact words ("но пока еще не") back the seam, so the
    # mangled "развернул" -> "развернуто" may cut the whole re-transcribed run.
    segments = [
        "со всеми ошибками, логами и так далее. Но пока еще не развернул.",
        "Но пока еще не развернуто, приходится заниматься вручную.",
    ]
    assert aw._dedup_overlap_join(segments) == (
        "со всеми ошибками, логами и так далее. Но пока еще не развернул. "
        "приходится заниматься вручную."
    )


def test_overlap_join_coincidental_earlier_match_does_not_hide_the_seam():
    # From the log: "было" sits in both windows, before the seam on prev's side
    # but after it on nxt's. A global alignment took it and dropped the real
    # seam word, which crosses it — the paste read "модель... модель сама".
    segments = [
        "Или дело в том, что мы эту ситуацию выявили до того, как было "
        "добавлено расписание, и поэтому модель...",
        "модель сама подобрала урок чтения, потому что не было ориентира на "
        "конечный список уроков.",
    ]
    assert aw._dedup_overlap_join(segments).count("модель") == 1


@pytest.mark.parametrize("prev, nxt, k", [
    # "если сегодня" (2 words) outscored the seam's "будет вчера" in difflib.
    ("То есть, если сегодня вторник, тогда будет вчера.",
     "Будет вчера и завтра. Если сегодня понедельник, то пятница.", 2),
    ("главным героем девочку, то возникает диссонанс.",
     "диссонанс. То есть у нас есть отдельные рисунки.", 1),
])
def test_overlap_word_count_pins_prev_final_word(prev, nxt, k):
    assert aw._overlap_word_count(prev, nxt)[0] == k


def test_overlap_join_seam_repeating_its_last_word_cuts_the_whole_run():
    # "на" occurs twice in nxt's head; the first is better-matched by less.
    segments = [
        "то ставить стоп либо на промпт, либо на",
        "либо на промпт, либо на ключевые кадры.",
    ]
    assert aw._dedup_overlap_join(segments) == (
        "то ставить стоп либо на промпт, либо на ключевые кадры."
    )


def test_overlap_join_exact_anchor_outranks_fuzzy_one():
    # "телефоне"~"телефон" scores more corroboration but would eat "или в".
    segments = [
        "Это телефон ждет сервер или сервер телефон?",
        "сервер телефон, или в телефоне какая-то фигня.",
    ]
    assert "или в телефоне" in aw._dedup_overlap_join(segments)


def test_seam_words_alike_is_position_blind_not_a_homophone_test():
    # Guards the documented contract: this predicate is only sound because it is
    # asked about prev's final word. It deliberately accepts near-homophones
    # that similarity alone cannot separate from the true pair.
    assert aw._seam_words_alike("сервера", "сервиса")  # the true pair: ratio 71
    assert aw._seam_words_alike("кода", "когда")       # ratio 89 — accepted, by design
    assert not aw._seam_words_alike("может", "можно")
    assert not aw._seam_words_alike("он", "она")       # short: exact-only


def test_overlap_join_without_rapidfuzz_falls_back_to_exact(monkeypatch):
    # rapidfuzz is optional: the mangled-word fallback goes quiet and the join
    # degrades to the old exact behaviour rather than raising.
    monkeypatch.setattr(aw, "_rf_fuzz", None)
    monkeypatch.setattr(aw, "_rf_jaro", None)
    segments = ["подгружать с внешнего сервера", "Сервиса."]
    assert aw._dedup_overlap_join(segments) == "подгружать с внешнего сервера Сервиса."
    # Exact seams still dedup without it.
    assert aw._dedup_overlap_join(["a b c d e", "d e f g"]) == "a b c d e f g"


# ---------- glossary layer-A gating ----------

def _writer_with_glossary(flags: dict, *, empty: bool):
    """Bare writer with a fake config (flag dict) and a stub glossary."""
    w = _bare_writer()
    w.config = SimpleNamespace(
        get=lambda k, d=None: flags.get(k, d), llm_max_tokens=4000
    )
    w.glossary = SimpleNamespace(
        is_empty=empty,
        llm_block=lambda: "" if empty else "- Acme Corp",
    )
    return w


def test_glossary_block_none_when_master_switch_off():
    w = _writer_with_glossary(
        {"GLOSSARY_ENABLED": "false", "GLOSSARY_LLM_CORRECTION": "true"}, empty=False
    )
    assert w._glossary_block("GLOSSARY_LLM_CORRECTION") is None


def test_glossary_block_none_when_layer_flag_off():
    w = _writer_with_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_LLM_REWRITE": "false"}, empty=False
    )
    assert w._glossary_block("GLOSSARY_LLM_REWRITE") is None


def test_glossary_block_none_when_empty():
    w = _writer_with_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_LLM_CORRECTION": "true"}, empty=True
    )
    assert w._glossary_block("GLOSSARY_LLM_CORRECTION") is None


def test_glossary_block_present_when_enabled_and_nonempty():
    w = _writer_with_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_LLM_CORRECTION": "true"}, empty=False
    )
    assert w._glossary_block("GLOSSARY_LLM_CORRECTION") == "- Acme Corp"


def _client_capturing_user_content():
    """MagicMock OpenAI client; returns a fixed reply, lets us read the prompt."""
    from unittest.mock import MagicMock

    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))]
    )
    return client


def test_normalize_to_primary_injects_glossary_rule_when_active():
    w = _writer_with_glossary(
        {
            "GLOSSARY_ENABLED": "true",
            "GLOSSARY_LLM_CORRECTION": "true",
            "PRIMARY_LANGUAGE": "English",
        },
        empty=False,
    )
    w.client = _client_capturing_user_content()
    w._normalize_to_primary("some raw text")
    user_content = w.client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
    assert "Acme Corp" in user_content
    assert "canonical" in user_content.lower()


def test_normalize_to_primary_omits_glossary_rule_when_off():
    w = _writer_with_glossary(
        {
            "GLOSSARY_ENABLED": "false",
            "GLOSSARY_LLM_CORRECTION": "true",
            "PRIMARY_LANGUAGE": "English",
        },
        empty=False,
    )
    w.client = _client_capturing_user_content()
    w._normalize_to_primary("some raw text")
    user_content = w.client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
    assert "canonical" not in user_content.lower()
    assert "7." not in user_content  # no appended 7th rule


def test_glossary_layers_gate_independently():
    # Correction on, rewrite off — same glossary, different layer flags.
    w = _writer_with_glossary(
        {
            "GLOSSARY_ENABLED": "true",
            "GLOSSARY_LLM_CORRECTION": "true",
            "GLOSSARY_LLM_REWRITE": "false",
        },
        empty=False,
    )
    assert w._glossary_block("GLOSSARY_LLM_CORRECTION") == "- Acme Corp"
    assert w._glossary_block("GLOSSARY_LLM_REWRITE") is None


# ---------- glossary layer-B gating (ASR bias) ----------

def _writer_with_asr_glossary(flags: dict, *, empty: bool):
    """Bare writer whose stub glossary exposes asr_prompt()/hotwords()."""
    w = _bare_writer()
    w.config = SimpleNamespace(get=lambda k, d=None: flags.get(k, d))
    w.glossary = SimpleNamespace(
        is_empty=empty,
        asr_prompt=lambda max_chars=600: "" if empty else "Acme Corp, Z-tuning",
        hotwords=lambda max_chars=1000: "" if empty else "Acme Corp, Z-tuning",
    )
    return w


def test_glossary_asr_active_gating():
    on = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    assert on._glossary_asr_active() is True
    # master off
    assert _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "false", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )._glossary_asr_active() is False
    # layer flag off
    assert _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "false"}, empty=False
    )._glossary_asr_active() is False
    # empty glossary
    assert _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "true"}, empty=True
    )._glossary_asr_active() is False


def test_whisper_glossary_kwargs_present_when_active():
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    assert w._whisper_glossary_kwargs() == {"hotwords": "Acme Corp, Z-tuning"}


def test_whisper_glossary_kwargs_empty_when_off():
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "false", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    assert w._whisper_glossary_kwargs() == {}


def _cloud_client():
    """MagicMock OpenAI-compatible client; captures transcriptions.create kwargs."""
    from unittest.mock import MagicMock

    client = MagicMock()
    client.audio.transcriptions.create.return_value = SimpleNamespace(text="hi")
    return client


def test_cloud_transcribe_passes_prompt_when_active(tmp_path):
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF")
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    w._whisper_language_hint = lambda: None
    client = _cloud_client()
    w._transcribe_via_cloud(str(audio), client, "openai", "whisper-1")
    kwargs = client.audio.transcriptions.create.call_args.kwargs
    assert kwargs["prompt"] == "Acme Corp, Z-tuning"


def test_cloud_transcribe_omits_prompt_when_off(tmp_path):
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF")
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "false", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    w._whisper_language_hint = lambda: None
    client = _cloud_client()
    w._transcribe_via_cloud(str(audio), client, "openai", "whisper-1")
    assert "prompt" not in client.audio.transcriptions.create.call_args.kwargs


# ---------- glossary layer-B echo scrub (ASR prompt echoed into the result) ----------

def test_transcribe_dispatch_scrubs_echo_when_active():
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    w.glossary.strip_asr_echo = lambda text: "clean speech."
    w.transcription_backend = "local"
    w._transcribe_via_local_whisper = lambda path, streaming=False: (
        "clean speech. Acme Corp, Z-tuning."
    )
    assert w._transcribe_audio_file("a.wav") == "clean speech."


def test_transcribe_dispatch_leaves_text_alone_when_layer_off():
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "false", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    # With layer B off no prompt was sent, so the scrub must not even run.
    w.glossary.strip_asr_echo = lambda text: pytest.fail(
        "strip_asr_echo must not be called when layer B is inactive"
    )
    w.transcription_backend = "local"
    w._transcribe_via_local_whisper = lambda path, streaming=False: "raw text"
    assert w._transcribe_audio_file("a.wav") == "raw text"


def test_cloud_transcribe_result_is_scrubbed(tmp_path):
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF")
    w = _writer_with_asr_glossary(
        {"GLOSSARY_ENABLED": "true", "GLOSSARY_ASR_BIAS": "true"}, empty=False
    )
    w.glossary.strip_asr_echo = lambda text: text.replace(" Acme Corp, Z-tuning.", "")
    w._whisper_language_hint = lambda: None
    w.transcription_backend = "openai"
    w.client = _cloud_client()
    w.client.audio.transcriptions.create.return_value = SimpleNamespace(
        text="hello world. Acme Corp, Z-tuning."
    )
    w.groq_client = None
    w.gemini_api_key = None
    w.config = SimpleNamespace(
        get=lambda k, d=None: {
            "GLOSSARY_ENABLED": "true",
            "GLOSSARY_ASR_BIAS": "true",
            "MODEL_OPENAI": "whisper-1",
        }.get(k, d),
        backend_priority=["openai"],
    )
    assert w._transcribe_audio_file(str(audio)) == "hello world."


# ---------- glossary layer-C scope (deterministic replacements) ----------

_FUZZY_ON = {
    "GLOSSARY_ENABLED": "true",
    "GLOSSARY_FUZZY_REPLACE": "true",
    "GLOSSARY_FUZZY_THRESHOLD": "88",
    "GLOSSARY_FUZZY_MAX_TERMS": "200",
}


def _writer_with_fuzzy(flags: dict, active_action: str, *, client):
    """Bare writer whose stub glossary spies on apply_replacements()."""
    w = _bare_writer()
    w.config = SimpleNamespace(
        get=lambda k, d=None: flags.get(k, d), llm_max_tokens=4000
    )
    calls = []
    w.glossary = SimpleNamespace(
        is_empty=False,
        llm_block=lambda: "- Acme",
        apply_replacements=lambda text, **kw: (calls.append(text) or f"CANON {text}"),
    )
    w._apply_calls = calls
    w.active_action = active_action
    w.client = client
    return w


_AI_ON = {**_FUZZY_ON, "DICTATION_AI_CORRECTION": "true"}


def test_layer_c_survives_ai_correction_without_client():
    w = _writer_with_fuzzy(_AI_ON, "quick", client=None)
    out = w._apply_action_transform("hello")
    assert w._apply_calls == ["hello"]      # layer C ran
    assert out == "CANON hello"             # ...and survived the no-client return


def test_layer_c_runs_before_ai_correction():
    w = _writer_with_fuzzy(_AI_ON, "quick", client=object())
    captured = {}
    w._normalize_to_primary = lambda raw: captured.__setitem__("raw", raw) or "norm"
    out = w._apply_action_transform("hello")
    assert captured["raw"] == "CANON hello"  # correction sees the C-corrected text
    assert out == "Norm"                     # ...and the capital comes last


def test_ai_correction_is_off_by_default():
    w = _writer_with_fuzzy(_FUZZY_ON, "quick", client=object())
    w._normalize_to_primary = lambda raw: pytest.fail("AI correction is opt-in")
    assert w._apply_action_transform("hello") == "CANON hello"


def test_ai_correction_failure_pastes_the_cleaned_text_and_notifies():
    flags = {**_AI_ON, "GLOSSARY_FUZZY_REPLACE": "false", "QUICK_CLEAN_FILLERS": "true"}
    w = _writer_with_fuzzy(flags, "quick", client=object())
    notified = []
    w._notify_api_error = lambda ctx, e, provider=None: notified.append((ctx, provider))

    def _boom(raw):
        raise TimeoutError("watchdog")
    w._normalize_to_primary = _boom
    assert w._apply_action_transform("э-э, привет") == "Привет"
    assert notified == [("postprocess", "OpenAI")]


def test_dictation_strips_fillers_whatever_recognized_it():
    flags = {"QUICK_CLEAN_FILLERS": "true"}
    w = _writer_with_fuzzy(flags, "quick", client=None)
    assert w._apply_action_transform("так, эм, работает") == "Так, работает"
    w = _writer_with_fuzzy({"QUICK_CLEAN_FILLERS": "false"}, "quick", client=None)
    assert w._apply_action_transform("так, эм, работает") == "Так, эм, работает"


def test_layer_c_skipped_for_translate(monkeypatch):
    import services.text_operations as ops

    monkeypatch.setattr(ops, "translate_to_language", lambda *a, **k: "TRANSLATED")
    w = _writer_with_fuzzy(_FUZZY_ON, "translate", client=object())
    out = w._apply_action_transform("hello")
    assert w._apply_calls == []              # layer C must NOT touch translate
    assert out == "TRANSLATED"


def test_layer_c_skipped_for_custom(monkeypatch):
    import services.text_operations as ops

    monkeypatch.setattr(ops, "rewrite_text", lambda *a, **k: "REWRITTEN")
    flags = {**_FUZZY_ON, "HOTKEY_CUSTOM_STYLE": "casual"}
    w = _writer_with_fuzzy(flags, "custom", client=object())
    out = w._apply_action_transform("hello")
    assert w._apply_calls == []
    assert out == "REWRITTEN"


def test_layer_c_not_run_when_flag_off():
    flags = {**_FUZZY_ON, "GLOSSARY_FUZZY_REPLACE": "false"}
    w = _writer_with_fuzzy(flags, "quick", client=None)
    out = w._apply_action_transform("hello")
    assert w._apply_calls == []
    assert out == "Hello"


# ---------- live transcription resync after a settings save ----------

class _FakeConfig:
    """Minimal Config stand-in: secrets, priority, values, and a recorded set()."""

    def __init__(self, *, secrets=None, priority=None, values=None):
        self._secrets = dict(secrets or {})
        self.backend_priority = list(priority or [])
        self._values = dict(values or {})
        self.sets: dict[str, str] = {}

    def get_secret(self, key):
        return self._secrets.get(key)

    def get(self, key, default=None):
        return self._values.get(key, default)

    def set(self, key, value):
        self.sets[key] = value
        self._values[key] = value

    def set_backend_priority(self, backends):
        self.backend_priority = list(backends)
        self.sets["BACKEND_PRIORITY"] = ",".join(backends)


def _patch_openai(monkeypatch):
    """Replace openai.OpenAI with a recorder; returns the list of kwargs seen."""
    calls: list[dict] = []

    def _factory(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(**kwargs)

    monkeypatch.setattr(aw.openai, "OpenAI", _factory)
    return calls


def test_build_cloud_clients_from_secrets(monkeypatch):
    calls = _patch_openai(monkeypatch)
    w = _bare_writer()
    w.config = _FakeConfig(secrets={
        "OPEN_AI_API_KEY": "sk-x", "GROQ_API_KEY": "gk-y", "GEMINI_API_KEY": "gm-z",
    })
    w._build_cloud_clients()

    assert w.client is not None
    assert w.groq_client is not None
    assert w.gemini_api_key == "gm-z"  # no client object — the key IS the client
    # Groq must be built against the Groq base_url; OpenAI must not be.
    groq_calls = [c for c in calls if c.get("base_url") == aw.GROQ_BASE_URL]
    assert len(groq_calls) == 1 and groq_calls[0]["api_key"] == "gk-y"
    assert any(c.get("base_url") is None and c["api_key"] == "sk-x" for c in calls)


def test_build_cloud_clients_none_without_secrets(monkeypatch):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    w.config = _FakeConfig(secrets={})
    w._build_cloud_clients()
    assert w.client is None
    assert w.groq_client is None
    assert w.gemini_api_key is None


def test_reload_transcription_settings_repicks_by_priority(monkeypatch):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    reinit = []
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: reinit.append(True))
    w.config = _FakeConfig(
        secrets={"GROQ_API_KEY": "gk"},  # only Groq has a key
        priority=["groq", "openai", "local"],
        values={"MODEL_GROQ": "whisper-large-v3-turbo", "USE_DEVICE": "cpu"},
    )
    w.reload_transcription_settings()

    assert w.transcription_backend == "groq"
    assert w.whisper_model_name == "whisper-large-v3-turbo"
    assert w.config.sets["TRANSCRIPTION_BACKEND"] == "groq"
    assert w.config.sets["WHISPER_MODEL"] == "whisper-large-v3-turbo"
    assert reinit == [True]  # background reload kicked exactly once


def test_reload_reads_audio_capture_settings(monkeypatch):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: None)
    w.config = _FakeConfig(
        secrets={},
        priority=["local"],
        values={
            "MODEL_LOCAL": "small",
            "USE_DEVICE": "cpu",
            "AUDIO_ENHANCE": "off",
            "INPUT_DEVICE": "name::Desk Mic",
        },
    )
    w.reload_transcription_settings()
    assert w._audio_enhance_profile == "off"
    assert w._input_device_config == "name::Desk Mic"


def test_write_transcription_wav_calls_prepare(monkeypatch, tmp_path):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    w.fs = 16000
    w._audio_enhance_profile = "light"
    calls = []

    def fake_prepare(samples, sample_rate, profile="light"):
        calls.append((sample_rate, profile, np.asarray(samples).shape))
        return np.asarray(samples, dtype=np.int16).reshape(-1)

    written = []

    def fake_wav_write(path, rate, data):
        written.append((path, rate, np.asarray(data).dtype, np.asarray(data).shape))

    monkeypatch.setattr(aw, "prepare_for_transcription", fake_prepare)
    monkeypatch.setattr(aw.wav, "write", fake_wav_write)

    pcm = np.zeros((1600, 1), dtype=np.int16)
    path = str(tmp_path / "seg.wav")
    w._write_transcription_wav(path, pcm)
    assert calls == [(16000, "light", (1600, 1))]
    assert written[0][0] == path
    assert written[0][1] == 16000
    assert written[0][2] == np.int16


def test_reload_picks_local_without_cloud_creds(monkeypatch):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: None)
    w.config = _FakeConfig(
        secrets={},
        priority=["openai", "groq", "local"],
        values={"MODEL_LOCAL": "small", "USE_DEVICE": "cuda"},
    )
    w.reload_transcription_settings()

    assert w.transcription_backend == "local"
    assert w.whisper_model_name == "small"
    assert w.use_device == "cuda"


def test_reload_overrides_in_session_tray_pick(monkeypatch):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: None)
    w.transcription_backend = "openai"  # a manual tray pick earlier this session
    w.config = _FakeConfig(
        secrets={"GROQ_API_KEY": "gk"},
        priority=["groq", "local"],  # openai not even in the list now
        values={"MODEL_GROQ": "whisper-large-v3-turbo", "USE_DEVICE": "cpu"},
    )
    w.reload_transcription_settings()
    # Settings is the source of truth: the save re-resolves to groq.
    assert w.transcription_backend == "groq"


def test_reload_rebuilds_client_so_new_key_works(monkeypatch):
    _patch_openai(monkeypatch)
    w = _bare_writer()
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: None)
    # Start credless on local (clients None).
    w.client = None
    w.groq_client = None
    w.transcription_backend = "local"
    cfg = _FakeConfig(
        secrets={},
        priority=["openai", "local"],
        values={
            "MODEL_OPENAI": "gpt-4o-mini-transcribe",
            "MODEL_LOCAL": "small",
            "USE_DEVICE": "cpu",
        },
    )
    w.config = cfg
    # User adds an OpenAI key via Settings (persisted to the credential store).
    cfg._secrets["OPEN_AI_API_KEY"] = "sk-new"
    w.reload_transcription_settings()

    assert w.client is not None  # rebuilt from the new key
    assert w.transcription_backend == "openai"  # now creds-aware → flips to cloud
    assert w.whisper_model_name == "gpt-4o-mini-transcribe"


# ---------- tray model pick promotes the backend in BACKEND_PRIORITY ----------

def test_promote_backend_priority_moves_to_front():
    w = _bare_writer()
    w.config = _FakeConfig(priority=["openai", "groq", "local"])
    w._promote_backend_priority("local")
    # The defensive top-up also appends any backend missing from the stored
    # list (here: gemini), so every backend stays reachable.
    assert w.config.backend_priority == ["local", "openai", "groq", "gemini"]
    assert w.config.sets["BACKEND_PRIORITY"] == "local,openai,groq,gemini"
    # Idempotent when the backend is already the head.
    w._promote_backend_priority("local")
    assert w.config.backend_priority == ["local", "openai", "groq", "gemini"]


def test_promote_backend_priority_tops_up_missing_backends():
    w = _bare_writer()
    w.config = _FakeConfig(priority=["local"])  # truncated list
    w._promote_backend_priority("openai")
    order = w.config.backend_priority
    assert order[0] == "openai"
    assert set(order) == {"openai", "groq", "gemini", "local"}  # all backends reachable


def test_change_transcription_model_promotes_local(monkeypatch):
    w = _bare_writer()
    reinit = []
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: reinit.append(True))
    w.config = _FakeConfig(
        priority=["openai", "groq", "local"],
        values={"MODEL_LOCAL": "small"},
    )
    w.change_transcription_model("large-v3")  # a local model

    assert w.transcription_backend == "local"
    assert w.whisper_model_name == "large-v3"
    assert w.config.backend_priority[0] == "local"  # Whisper is now the head
    assert w.config.sets["TRANSCRIPTION_BACKEND"] == "local"
    assert w.config.sets["WHISPER_MODEL"] == "large-v3"
    assert w.config.sets["MODEL_LOCAL"] == "large-v3"
    assert reinit == [True]


def test_change_transcription_model_promotes_cloud(monkeypatch):
    w = _bare_writer()
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: None)
    w.config = _FakeConfig(priority=["openai", "groq", "local"])
    w.change_transcription_model("whisper-large-v3-turbo")  # a Groq model

    assert w.transcription_backend == "groq"
    assert w.config.backend_priority[0] == "groq"


def test_change_transcription_model_unknown_is_noop(monkeypatch):
    w = _bare_writer()
    reinit = []
    monkeypatch.setattr(w, "_reinit_backend_async", lambda: reinit.append(True))
    w.config = _FakeConfig(priority=["openai", "groq", "local"])
    w.change_transcription_model("definitely-not-a-model")

    assert "BACKEND_PRIORITY" not in w.config.sets  # priority untouched
    assert reinit == []  # no background reload


# ---------- quick hotkey: no LLM, layer C only ----------

class _ExplodingClient:
    def __getattr__(self, name):
        raise AssertionError("quick mode must not call the LLM")


def test_quick_runs_layer_c_and_skips_llm():
    w = _writer_with_fuzzy(_FUZZY_ON, "quick", client=_ExplodingClient())
    w._normalize_to_primary = lambda raw: pytest.fail("no normalize in quick")
    assert w._apply_action_transform("hello") == "CANON hello"
    assert w._apply_calls == ["hello"]
    # Layer C runs first, then the capital — on whatever it produced.
    w = _writer_with_fuzzy({**_FUZZY_ON, "GLOSSARY_FUZZY_REPLACE": "false"}, "quick",
                           client=_ExplodingClient())
    assert w._apply_action_transform("после") == "После"


def test_quick_without_glossary_pastes_raw():
    flags = {**_FUZZY_ON, "GLOSSARY_FUZZY_REPLACE": "false"}
    w = _writer_with_fuzzy(flags, "quick", client=_ExplodingClient())
    assert w._apply_action_transform("hello") == "Hello"


@pytest.mark.parametrize("raw, out", [
    ("после сохранения продолжай", "После сохранения продолжай"),
    ("  «давай» так", "  «Давай» так"),
    ("Уже с заглавной.", "Уже с заглавной."),
    ("iPhone не трогаем", "iPhone не трогаем"),
    ("2G включи", "2G включи"),
    ("https://example.com открой", "https://example.com открой"),
    ("www.example.com", "www.example.com"),
    ("user@mail.ru напиши", "user@mail.ru напиши"),
    ("ёлка", "Ёлка"),
    ("", ""),
    ("  ", "  "),
])
def test_capitalize_first(raw, out):
    assert aw.capitalize_first(raw) == out


# ---------- realtime session thread ----------

class _FakeSession:
    def __init__(self, result=None, error=None):
        self.sent = b""
        self.result = result
        self.error = error

    def start(self):
        pass

    def send_pcm(self, pcm):
        self.sent += pcm

    def finish(self):
        if self.error:
            raise self.error
        return self.result


@pytest.mark.parametrize("flag, expected", [("true", "true"), ("false", "false")])
def test_realtime_url_follows_quick_clean_fillers(flag, expected):
    import urllib.parse

    w = _bare_writer()
    w.config = SimpleNamespace(get=lambda k, d=None: {"QUICK_CLEAN_FILLERS": flag}.get(k, d))
    w._glossary_asr_active = lambda: False
    w._whisper_language_hint = lambda: "ru"
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(w._realtime_url()).query)
    assert q["no_verbatim"] == [expected]


def _realtime_writer(monkeypatch, session):
    from services import elevenlabs_realtime

    monkeypatch.setattr(
        elevenlabs_realtime, "RealtimeSession", lambda key, url: session
    )
    w = _bare_writer()
    w.elevenlabs_api_key = "k"
    w._realtime_url = lambda: "wss://x"
    w._session_gen = 1
    w.streaming = False
    w.transcribed_segments = []
    w.ui_bridge = SimpleNamespace(safe_emit_status=lambda s: None)
    w._scrub_glossary_echo = lambda text: text
    w.notified = []
    w._notify_api_error = lambda ctx, exc, provider=None: w.notified.append((ctx, provider))
    w._notify_quick_fallback = lambda exc, provider: w.notified.append(("realtime_fallback", provider))
    w.audio_queue = aw.queue.Queue()
    w.audio_queue.put(np.array([[1], [2]], dtype=np.int16))
    w.audio_queue.put(np.array([[3]], dtype=np.int16))
    return w


def test_realtime_thread_streams_pcm_and_stores_transcript(monkeypatch):
    session = _FakeSession(result="git status")
    w = _realtime_writer(monkeypatch, session)
    w._transcribe_frames_batch = lambda frames: pytest.fail("no fallback on success")
    w.realtime_transcribe(session_gen=1)
    assert session.sent == np.array([1, 2, 3], dtype=np.int16).tobytes()
    assert w.transcribed_segments == ["git status"]
    assert w.notified == []


def test_realtime_failure_replays_audio_through_batch_chain(monkeypatch):
    from services.elevenlabs_realtime import ElevenLabsApiError

    session = _FakeSession(error=ElevenLabsApiError("down", kind="network"))
    w = _realtime_writer(monkeypatch, session)
    replayed = []
    w._transcribe_frames_batch = lambda frames: replayed.append(frames) or "from batch"
    w.realtime_transcribe(session_gen=1)
    assert len(replayed[0]) == 2                # every captured frame replayed
    assert w.transcribed_segments == ["from batch"]
    assert w.notified == [("realtime_fallback", "ElevenLabs")]


def test_realtime_failure_with_failed_replay_leaves_the_notice_to_the_chain(monkeypatch):
    from services.elevenlabs_realtime import ElevenLabsApiError

    session = _FakeSession(error=ElevenLabsApiError("down", kind="network"))
    w = _realtime_writer(monkeypatch, session)
    w._transcribe_frames_batch = lambda frames: ""   # chain failed (reports itself)
    w.realtime_transcribe(session_gen=1)
    assert w.notified == []


def test_realtime_result_from_stale_session_lands_in_its_own_take(monkeypatch):
    # A press during the previous take's finish() starts a new take. The old
    # transcript used to be dropped as "stale" — the words were lost. It now
    # goes to the old take (whose stop_recording pastes it), never to the live.
    w = _realtime_writer(monkeypatch, _FakeSession(result="late"))
    old = aw._Take(gen=1)
    old.audio_queue, w.audio_queue = w.audio_queue, aw.queue.Queue()
    old.stopped.set()
    live = aw._Take(gen=2)
    w._session_gen, w._take, w.transcribed_segments = 2, live, live.segments
    w.realtime_transcribe(session_gen=1, take=old)
    assert old.segments == ["late"]
    assert live.segments == []


# ---------- overlapping takes (the 2026-12-15 freeze) ----------

def _tail_writer(monkeypatch):
    """A writer at the end of process_text, with the reset observable."""
    w = _bare_writer()
    w._session_gen = 1
    w.active_action = "quick"
    w._skip_next_paste = True                  # no paste: nothing to stub there
    w._foreground_was_own = False
    w._prev_foreground_hwnd = 0
    w.ui_bridge = SimpleNamespace(
        statuses=[], safe_emit_status=lambda s: w.ui_bridge.statuses.append(s),
        transcript_ready=SimpleNamespace(emit=lambda t: None))
    w.history_manager = SimpleNamespace(add=lambda *a, **k: None)
    w._apply_action_transform = lambda text: text
    w.rearmed = []
    w.press_and_talk = lambda: w.rearmed.append(True)
    w.transcription_thread = "live thread"
    w.transcribed_segments = []
    w.recording_timer = "live timer"
    w.mouse_hook = None
    monkeypatch.setattr(aw.pyperclip, "copy", lambda t: None)
    return w


def test_press_during_the_settle_delay_keeps_the_new_take(monkeypatch):
    # The incident: the previous take checked "still current?", slept 300 ms,
    # then reset — a press inside the sleep had its thread handle wiped, so
    # its stop found nothing, and the indicator hung on "processing".
    w = _tail_writer(monkeypatch)

    def _press_during_sleep(seconds):
        if seconds == 0.3:
            w._session_gen = 2                 # start_recording of the next take
    monkeypatch.setattr(aw.time, "sleep", _press_during_sleep)

    w.process_text("text", session_gen=1)

    assert w.transcription_thread == "live thread"
    assert w.recording_timer == "live timer"
    assert w.rearmed == []


def test_tail_resets_when_no_new_take_started(monkeypatch):
    w = _tail_writer(monkeypatch)
    monkeypatch.setattr(aw.time, "sleep", lambda s: None)
    w.process_text("text", session_gen=1)
    assert w.transcription_thread is None
    assert w.rearmed == [True]
    assert w.ui_bridge.statuses[-1] == "idle"


def test_stop_reads_its_own_take_after_a_new_one_started(monkeypatch):
    w = _bare_writer()
    take = aw._Take(gen=1)
    w._take, w._session_gen = take, 1
    w.is_recording, w.streaming = True, True
    w.stream = SimpleNamespace(stop=lambda: None, close=lambda: None)
    w.mouse_hook = None
    w.recording_timer = None
    w.ui_bridge = SimpleNamespace(safe_emit_status=lambda s: None)
    w._prepare_standby_stream = lambda: None
    pasted = []
    w.process_text = lambda text, session_gen=None: pasted.append((text, session_gen))

    class _Worker:
        # Finishing the old take while the user already started the next one.
        def join(self, timeout=None):
            w._take = aw._Take(gen=2)
            w._session_gen = 2
            w.transcription_thread = "next take's thread"
            take.segments.append("old words")

        def is_alive(self):
            return False
    w.transcription_thread = _Worker()

    w.stop_recording()

    assert pasted == [("old words", 1)]


def test_safety_timer_of_an_old_take_does_not_stop_a_new_one():
    w = _bare_writer()
    w._session_gen, w.is_recording = 2, True
    w.stop_recording = lambda: pytest.fail("stopped someone else's take")
    w._safety_stop(1)


@pytest.mark.parametrize("pref, gemini, eleven, expected", [
    (None, "g", "e", "gemini"),                 # default prefers Gemini
    ("elevenlabs", "g", "e", "elevenlabs"),
    ("elevenlabs", "g", None, "gemini"),        # preferred key missing → the other
    ("gemini", None, "e", "elevenlabs"),
    ("bogus", "g", "e", "gemini"),
    ("gemini", None, None, None),               # no key → batch chain
])
def test_pick_quick_engine(pref, gemini, eleven, expected):
    w = _bare_writer()
    w.config = SimpleNamespace(get=lambda k, d=None: {"QUICK_ENGINE": pref}.get(k, d))
    w.gemini_api_key, w.elevenlabs_api_key = gemini, eleven
    assert w._pick_quick_engine() == expected


def _gemini_writer(monkeypatch, session, clean_fillers="true"):
    from services import gemini_live

    opened = []
    monkeypatch.setattr(
        gemini_live, "LiveSession", lambda key, setup: opened.append((key, setup)) or session
    )
    w = _realtime_writer(monkeypatch, session)
    w._quick_engine = "gemini"
    w.gemini_api_key = "gk"
    w._gemini_live_setup = lambda: {"model": "models/gemini-3.5-transcribe-live"}
    w.config = SimpleNamespace(get=lambda k, d=None: {"QUICK_CLEAN_FILLERS": clean_fillers}.get(k, d))
    w.opened = opened
    return w


def test_gemini_session_stores_the_transcript_as_heard(monkeypatch):
    # Fillers are dictation's cleanup (_dictation_text), not the session's:
    # translate/custom get the transcript as heard and their LLM tidies it.
    session = _FakeSession(result="Три промпта, э-э, три стиля.")
    w = _gemini_writer(monkeypatch, session, clean_fillers="true")
    w.realtime_transcribe(session_gen=1)
    assert w.opened == [("gk", {"model": "models/gemini-3.5-transcribe-live"})]
    assert session.sent == np.array([1, 2, 3], dtype=np.int16).tobytes()
    assert w.transcribed_segments == ["Три промпта, э-э, три стиля."]


def test_gemini_failure_replays_through_batch_and_names_gemini(monkeypatch):
    from services.gemini_transcribe import GeminiApiError

    w = _gemini_writer(monkeypatch, _FakeSession(error=GeminiApiError("down")))
    w._transcribe_frames_batch = lambda frames: "from batch"
    w.realtime_transcribe(session_gen=1)
    assert w.transcribed_segments == ["from batch"]
    assert w.notified == [("realtime_fallback", "Gemini")]


def test_gemini_live_setup_uses_languages_and_glossary():
    w = _bare_writer()
    w.config = SimpleNamespace(get=lambda k, d=None: {"SECONDARY_LANGUAGE": "English"}.get(k, d))
    w._whisper_language_hint = lambda: "ru"
    w._glossary_asr_active = lambda: True
    w.glossary = SimpleNamespace(canonical_terms=lambda: ["OmniVerte"])
    tr = w._gemini_live_setup()["inputAudioTranscription"]
    assert tr["languageCodes"] == ["ru-RU", "en-US"]
    assert tr["customVocabulary"] == ["OmniVerte"]


# ---------- history kind of a hotkey action ----------

def _writer_for_action(action, values, monkeypatch, result="out"):
    import services.text_operations as ops

    w = _bare_writer()
    w.config = SimpleNamespace(get=lambda k, d=None: values.get(k, d), llm_max_tokens=4000)
    w.glossary = SimpleNamespace(is_empty=True)
    w._glossary_block = lambda flag: None
    w.active_action = action
    w.client = object()
    monkeypatch.setattr(ops, "translate_to_language", lambda *a, **k: result)
    monkeypatch.setattr(ops, "rewrite_text", lambda *a, **k: result)
    return w


def test_translate_hotkey_is_recorded_as_translation(monkeypatch):
    w = _writer_for_action("translate", {"SECONDARY_LANGUAGE": "Russian"}, monkeypatch)
    assert w._apply_action_transform("hello") == "out"
    assert w._last_history == ("translation", {"direction": "→ RU"})


@pytest.mark.parametrize("style", ["casual", "professional", "custom"])
def test_custom_hotkey_is_recorded_by_style(monkeypatch, style):
    w = _writer_for_action(
        "custom", {"HOTKEY_CUSTOM_STYLE": style, "CUSTOM_STYLE_PROMPT": "Be brief"}, monkeypatch
    )
    w._apply_action_transform("hello")
    assert w._last_history == (style, {})


def test_failed_llm_step_stays_a_transcription(monkeypatch):
    w = _writer_for_action("translate", {}, monkeypatch, result="")
    assert w._apply_action_transform("hello") == "hello"
    assert w._last_history == ("transcription", {})
