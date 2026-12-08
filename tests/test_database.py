from sqlalchemy import Engine, text


def test_runs_against_the_test_database(engine: Engine) -> None:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT current_database()"))
        database_name = result.scalar_one()

    assert database_name == "scriptdeck_test"
