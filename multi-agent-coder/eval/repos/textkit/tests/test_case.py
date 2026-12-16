from textkit import camel_to_snake, snake_to_camel, title_case


def test_camel_to_snake_simple():
    assert camel_to_snake("userName") == "user_name"
    assert camel_to_snake("UserName") == "user_name"


def test_camel_to_snake_acronyms():
    assert camel_to_snake("HTTPServerError") == "http_server_error"
    assert camel_to_snake("parseJSONBody") == "parse_json_body"
    assert camel_to_snake("getHTTP") == "get_http"


def test_snake_to_camel():
    assert snake_to_camel("user_name") == "userName"
    assert snake_to_camel("user_name", upper_first=True) == "UserName"
    assert snake_to_camel("__") == ""


def test_title_case_small_words():
    assert title_case("a tale of two cities") == "A Tale of Two Cities"


def test_title_case_last_word_capitalized():
    assert title_case("what are you looking at") == "What Are You Looking At"
