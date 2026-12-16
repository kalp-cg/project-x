from confkit.dotenv import parse_dotenv


def test_hash_inside_value_is_kept():
    assert parse_dotenv("URL=postgres://app:pa#ss@db/app")["URL"] == "postgres://app:pa#ss@db/app"


def test_comment_after_whitespace_is_dropped():
    assert parse_dotenv("PORT=8080  # web")["PORT"] == "8080"
    assert parse_dotenv("NOTE='a # b'")["NOTE"] == "a # b"
