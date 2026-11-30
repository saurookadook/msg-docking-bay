import uuid

import pytest

from ingest.slugs import (
    RedirectPlan,
    SlugPlan,
    plan_redirect_slugs,
    plan_slugs,
    slugify,
)
from models.base.facade import SlugKey

NU = "\N{GREEK SMALL LETTER NU}"
ZETA = "\N{GREEK CAPITAL LETTER ZETA}"
TURN_A = "\N{FOR ALL}"


def key(page_id: int | None, slug: str) -> SlugKey:
    return SlugKey(id=uuid.uuid7(), fandom_page_id=page_id, slug=slug)


class TestSlugify:
    @pytest.mark.parametrize(
        ("title", "slug"),
        [
            # ASCII titles: punctuation becomes a word break.
            ("RX-78-2 Gundam", "rx-78-2-gundam"),
            ("Mobile Suit Gundam: The Origin", "mobile-suit-gundam-the-origin"),
            # Greek letters and symbols, by their English names.
            (f"RX-93 {NU} Gundam", "rx-93-nu-gundam"),
            (f"RX-93-{NU}2 Hi-{NU} Gundam", "rx-93-nu2-hi-nu-gundam"),
            (f"MSZ-010 {ZETA}{ZETA} Gundam", "msz-010-zetazeta-gundam"),
            (f"System-{TURN_A}99 {TURN_A} Gundam", "system-turn-a-99-turn-a-gundam"),
            (
                "ZGMF-X19A \N{INFINITY} Justice Gundam",
                "zgmf-x19a-infinite-justice-gundam",
            ),
            # Full-width forms fold to ASCII (NFKC).
            (
                (
                    "RX-79\N{FULLWIDTH LEFT SQUARE BRACKET}G"
                    "\N{FULLWIDTH RIGHT SQUARE BRACKET} Gundam Ground Type"
                ),
                "rx-79-g-gundam-ground-type",
            ),
            # Diacritics drop (NFKD).
            ("AMX-014 Döven Wolf", "amx-014-doven-wolf"),
            ("MS-18E Kämpfer", "ms-18e-kampfer"),
            # Non-ASCII punctuation is a word break too.
            (
                (
                    "RGM-79N GM Custom \N{LEFT ANGLE BRACKET}Silver Haze"
                    "\N{RIGHT ANGLE BRACKET}"
                ),
                "rgm-79n-gm-custom-silver-haze",
            ),
            ("MSM-07N Ram Z\N{RIGHT SINGLE QUOTATION MARK}Gok", "msm-07n-ram-z-gok"),
            (
                "It Moves? Gundam, Follow Your Dreams!",
                "it-moves-gundam-follow-your-dreams",
            ),
        ],
    )
    def test_folds_a_title(self, title: str, slug: str) -> None:
        assert slugify(title) == slug

    @pytest.mark.parametrize(
        "title",
        [
            "侍ノ弐 Sengoku Astray Gundam",
            "RGE-G2100A Clanche \N{WHITE STAR} Asta",
            "MMF-JG73L \N{NABLA}",
            "--",
            "",
        ],
    )
    def test_gives_no_slug_it_would_have_to_guess(self, title: str) -> None:
        assert slugify(title) is None


class TestPlanSlugs:
    def test_gives_new_pages_their_slugs(self) -> None:
        plan = plan_slugs({2586: "RX-78-2 Gundam", 7305: "MS-06F Zaku II"}, [])

        assert plan == SlugPlan(slugs={2586: "rx-78-2-gundam", 7305: "ms-06f-zaku-ii"})

    def test_keeps_an_unchanged_rows_slug(self) -> None:
        plan = plan_slugs({2586: "RX-78-2 Gundam"}, [key(2586, "rx-78-2-gundam")])

        assert plan == SlugPlan(slugs={2586: "rx-78-2-gundam"})

    def test_keeps_a_suffixed_slug_from_an_earlier_collision(self) -> None:
        plan = plan_slugs(
            {84207: "Gundam"},
            [key(2586, "gundam"), key(84207, "gundam-84207")],
        )

        assert plan.slugs == {84207: "gundam-84207"}

    def test_renames_a_row_and_redirects_its_old_slug(self) -> None:
        plan = plan_slugs({2586: "RX-78-2 Gundam"}, [key(2586, "gundam")])

        assert plan == SlugPlan(
            redirects={"gundam": 2586}, slugs={2586: "rx-78-2-gundam"}
        )

    def test_suffixes_a_new_page_whose_slug_is_taken(self) -> None:
        """The existing row keeps its slug, a row with no page too."""
        plan = plan_slugs(
            {2405: "Beam Saber", 9999: "Gundam"},
            [key(None, "beam-saber"), key(2586, "gundam")],
        )

        assert plan.slugs == {2405: "beam-saber-2405", 9999: "gundam-9999"}

    def test_lets_the_lowest_new_page_id_keep_the_bare_slug(self) -> None:
        plan = plan_slugs({84207: "Amuro Ray", 2461: "Amuro Ray"}, [])

        assert plan.slugs == {2461: "amuro-ray", 84207: "amuro-ray-84207"}

    def test_keeps_absent_pages_and_old_slugs_taken(self) -> None:
        """A slug freed by a rename is not reused in the same load."""
        plan = plan_slugs(
            {1: "Zaku", 3: "Dom"},
            [key(1, "dom"), key(2, "gouf")],
        )

        assert plan.slugs == {1: "zaku", 3: "dom-3"}
        assert plan.redirects == {"dom": 1}

    def test_lists_a_title_with_no_slug(self) -> None:
        plan = plan_slugs({1: "侍ノ弐", 2: "Zaku"}, [key(1, "samurai")])

        assert plan == SlugPlan(slugs={2: "zaku"}, unmapped=(1,))

    def test_lists_a_page_whose_suffixed_slug_is_taken_too(self) -> None:
        plan = plan_slugs({5: "Zaku"}, [key(1, "zaku"), key(None, "zaku-5")])

        assert plan == SlugPlan(unmapped=(5,))


class TestPlanRedirectSlugs:
    def test_turns_a_redirect_page_into_an_old_slug(self) -> None:
        plan = plan_redirect_slugs(
            redirects={"RX-78-2": 2586}, slug_owners={"rx-78-2-gundam": 2586}
        )

        assert plan == RedirectPlan(redirects={"rx-78-2": 2586})

    def test_skips_a_redirect_with_the_targets_own_slug(self) -> None:
        plan = plan_redirect_slugs(
            redirects={"RX-78-2_Gundam": 2586}, slug_owners={"rx-78-2-gundam": 2586}
        )

        assert plan == RedirectPlan()

    def test_skips_a_redirect_title_with_no_slug(self) -> None:
        assert (
            plan_redirect_slugs(redirects={"侍ノ弐": 1}, slug_owners={})
            == RedirectPlan()
        )

    def test_leaves_out_a_redirect_that_would_shadow_a_current_slug(self) -> None:
        plan = plan_redirect_slugs(
            redirects={"Zaku": 7305}, slug_owners={"zaku": 1000, "ms-06f-zaku-ii": 7305}
        )

        assert plan == RedirectPlan(ambiguous=("Zaku",))

    def test_leaves_out_a_slug_two_pages_claim(self) -> None:
        plan = plan_redirect_slugs(
            redirects={"Gundam": 2586, "GUNDAM": 27439}, slug_owners={}
        )

        assert plan == RedirectPlan(ambiguous=("GUNDAM", "Gundam"))

    def test_keeps_a_slug_two_titles_give_the_same_page(self) -> None:
        plan = plan_redirect_slugs(
            redirects={"MSG": 10, "Msg": 10}, slug_owners={"mobile-suit-gundam": 10}
        )

        assert plan == RedirectPlan(redirects={"msg": 10})
