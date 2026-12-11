from app.database import Database


def make_db(tmp_path):
    return Database(str(tmp_path / "test.db"))


def test_analysis_roundtrip(tmp_path):
    db = make_db(tmp_path)
    analysis_id = db.add_analysis(
        {
            "pair": "EUR/USD",
            "timeframe": "H1",
            "decision": "BUY",
            "direction": "BULLISH",
            "confidence": 70,
            "entry_low": 1.085,
            "entry_high": 1.086,
            "stop_loss": 1.082,
            "tp1": 1.090,
            "tp2": 1.093,
            "tp3": 1.096,
            "risk_reward": 1.5,
            "risk_pct": 0.5,
            "explanation": "Test",
            "payload": {"decision": "BUY"},
        }
    )
    assert db.count_analyses() == 1
    record = db.get_analysis(analysis_id)
    assert record["pair"] == "EUR/USD"
    assert record["payload"]["decision"] == "BUY"
    assert db.list_analyses()[0]["id"] == analysis_id
    db.delete_analysis(analysis_id)
    assert db.count_analyses() == 0


def test_pdf_roundtrip(tmp_path):
    db = make_db(tmp_path)
    pdf_id = db.add_pdf("Cours", "Price Action", "/tmp/x.pdf", 3, "support resistance")
    assert db.count_pdfs() == 1
    assert db.get_pdf(pdf_id)["title"] == "Cours"
    assert db.pdf_categories() == ["Price Action"]
    assert db.list_pdfs(query="support")
    db.delete_pdf(pdf_id)
    assert db.count_pdfs() == 0


def test_chat_roundtrip(tmp_path):
    db = make_db(tmp_path)
    db.add_chat(None, "user", "Bonjour")
    db.add_chat(None, "assistant", "Salut")
    rows = db.list_chat(None)
    assert [row["role"] for row in rows] == ["user", "assistant"]
    db.clear_chat(None)
    assert db.list_chat(None) == []


def test_stats(tmp_path):
    db = make_db(tmp_path)
    db.add_analysis(
        {
            "pair": "GBP/USD",
            "timeframe": "M15",
            "decision": "WAIT",
            "direction": "SIDEWAYS",
            "confidence": 30,
            "payload": {},
        }
    )
    stats = db.stats()
    assert stats["analyses"] == 1
    assert stats["last"]["decision"] == "WAIT"
