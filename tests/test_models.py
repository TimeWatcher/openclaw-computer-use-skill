from computer_use.models import Rect


def test_rect_center_and_expand() -> None:
    rect = Rect.from_xywh(10, 20, 30, 40)
    assert rect.center == (25, 40)
    assert rect.expand(5).to_xywh() == (5, 15, 40, 50)
