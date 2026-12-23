from peddy.ground import Track, strips

LEFT, MAIN = (-1920, 0, 0, 1080), (0, 0, 1920, 1080)
BARS = [(0, 1032, 1920, 1080), (-1920, 1032, 0, 1080)]


def test_the_taskbars_of_all_monitors_are_one_track():
    t = Track(strips([MAIN, LEFT], BARS))
    assert t.length == 3840
    assert [round(t.at(x)[0]) for x in (0, 1919, 1921, 3840)] == [-1920, -1, 1, 1920]
    assert t.at(100)[1] == 1032


def test_monitors_without_a_taskbar_are_left_out():
    assert [s.left for s in strips([MAIN, LEFT], BARS[:1])] == [0]
    assert [s.area for s in strips([MAIN, LEFT], [])] == [MAIN]


def test_a_hidden_or_upright_taskbar_leaves_the_bottom_of_the_screen():
    for bar in ((0, 1078, 1920, 1126), (0, 0, 60, 1080)):
        s, = strips([MAIN], [bar])
        assert s.ground == 1080


def test_it_climbs_to_a_higher_taskbar_without_a_jump():
    t = Track(strips([MAIN, (1920, -200, 3840, 880)], [BARS[0], (1920, 832, 3840, 880)]))
    heights = [t.at(x)[1] for x in range(1800, 2041)]
    assert heights[0] == 1032 and heights[-1] == 832
    assert max(abs(a - b) for a, b in zip(heights, heights[1:])) < 4


def test_the_nearest_place_to_where_it_is_let_go():
    t = Track(strips([MAIN, LEFT], BARS))
    assert t.nearest(-500, 300) == 1420 and t.nearest(700, 10) == 2620
    assert t.nearest(9000, 500) == 3839
