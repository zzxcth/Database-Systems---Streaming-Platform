import pytest

from . import ml_service


@pytest.mark.parametrize("top_k", [0, -1, 101, True, 2.5, "5", None])
def test_invalid_top_k(top_k):
    with pytest.raises(ValueError):
        ml_service.run_ml_pipeline(top_k=top_k)
    with pytest.raises(ValueError):
        ml_service.get_recommendations(1, "a@test", top_k)


def test_explicit_publication_only():
    with pytest.raises(ValueError):
        ml_service.run_ml_pipeline(publish_to_db="false")
    with pytest.raises(ValueError):
        ml_service.run_ml_pipeline(publish_to_db=True, force=True)


def test_backend_contract(engine, tmp_path):
    options = dict(engine=engine, state_dir=tmp_path)
    assert not ml_service.get_pipeline_status(**options)["published_today"]
    assert ml_service.run_ml_pipeline(**options)["status"] == "preview"
    assert ml_service.check_data_changes(**options)["has_changes"]
    result = ml_service.run_ml_pipeline(publish_to_db=True, **options)
    assert ml_service.get_pipeline_status(**options)["publication"] == result["publication"]
    assert not ml_service.check_data_changes(**options)["has_changes"]
    assert ml_service.run_ml_pipeline(force=True, **options)["status"] == "preview"
    result = ml_service.get_recommendations(1, "a@test", 1, engine)
    assert len(result) == 1
    assert result[0]["title"] == "Star"
    assert result[0]["recommendation_date"] == "2026-03-07"
    assert ml_service.get_recommendations(100, "a@test", engine=engine) == []


def test_missing_profile_in_latest_global_batch(engine, run):
    with engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO PROFILE VALUES (3,'a@test')")
        conn.exec_driver_sql("UPDATE RECOMMENDATION SET Profile_Id=3 WHERE Rec_Id=42")
        conn.exec_driver_sql("""INSERT INTO RATING
            SELECT Content_Id,5,'2026-03-07',3,'a@test',Content_Id FROM CONTENT""")
    run()
    assert ml_service.get_recommendations(3, "a@test", engine=engine) == []
