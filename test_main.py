import re
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from data import about_me_data, case_studies_data, contact_info_data, navbar_data, projects_data
import main
from main import app
from models import Project

# the site is served over https, so the tests talk to it the same way
client = TestClient(app, base_url="https://testserver")

# the visitors who drop by the site while the tests run
CLAIRE_IP = "1.1.1.1"
INDE_IP = "2.2.2.2"
MALENIA_IP = "3.3.3.3"


def all_copy():
    yield about_me_data.description
    yield about_me_data.summary
    yield about_me_data.headline
    for project in projects_data:
        yield project.description
        yield from project.highlights
    for study in case_studies_data:
        yield study.summary
        yield study.challenge
        yield study.outcome
        yield from study.approach


def skill_level_map():
    return {skill.name: skill.level for skill in about_me_data.skill_levels}


class TheCopyReadsWell(unittest.TestCase):
    """Claire reads the whole site out loud to Inde, and every line lands."""

    def test_the_copy_reads_clean_without_em_dashes(self):
        for text in all_copy():
            self.assertNotIn("\u2014", text)

    def test_the_bio_and_the_summary_agree_on_years_of_experience(self):
        self.assertIn(f"{about_me_data.years_of_experience}+ years", about_me_data.description)
        self.assertIn(f"{about_me_data.years_of_experience}+ years", about_me_data.summary)

    def test_the_about_opens_with_a_lead_paragraph_and_keeps_going(self):
        paragraphs = re.split(r"\n\s*\n", about_me_data.description)
        self.assertGreater(len(paragraphs), 1)

    def test_the_about_names_the_current_role(self):
        self.assertEqual(about_me_data.role, "Tech Lead & Engineering Manager")

    def test_the_prose_talks_about_how_and_leaves_the_tools_to_the_tags(self):
        # the stack already shows in the work tags and the skill bars, so the prose talks about how, not what
        for tool in about_me_data.main_stack + ["Terraform", "Kubernetes", "Lambda", "DynamoDB"]:
            self.assertNotIn(tool, about_me_data.description)

    def test_every_sentence_in_the_copy_is_said_just_once(self):
        sentences = [
            sentence.strip().lower()
            for text in all_copy()
            for sentence in re.split(r"[.!?]\s", text)
            if sentence.strip()
        ]
        self.assertEqual(len(sentences), len(set(sentences)))

    def test_the_summary_fits_a_recruiter_skim(self):
        self.assertLessEqual(len(about_me_data.summary), 420)

    def test_the_about_leaves_the_greeting_to_the_hero(self):
        self.assertNotIn("I'm Cristopher", about_me_data.description)

    def test_the_about_says_hi_to_the_characters_living_on_the_page(self):
        self.assertIn("Link and Jill", about_me_data.description)


class TheSkillsAddUp(unittest.TestCase):
    """Malenia tallies the skill bars and cards, and every number checks out."""


    def test_the_main_stack_shows_up_in_the_current_role(self):
        current_role_stack = projects_data[0].technologies
        for tech in about_me_data.main_stack:
            self.assertIn(tech, current_role_stack)

    def test_skill_levels_stay_between_one_and_five(self):
        for level in skill_level_map().values():
            self.assertIn(level, range(1, 6))

    def test_every_tool_from_the_work_history_has_a_skill_level(self):
        project_tools = {tech for project in projects_data for tech in project.technologies}
        for tool in project_tools:
            self.assertIn(tool, skill_level_map())

    def test_the_main_stack_leads_the_skill_levels(self):
        leading = [skill.name for skill in about_me_data.skill_levels[: len(about_me_data.main_stack)]]
        self.assertEqual(leading, about_me_data.main_stack)

    def test_each_skill_is_listed_only_once(self):
        names = [skill.name for skill in about_me_data.skill_levels]
        self.assertEqual(len(names), len(set(names)))

    def test_the_main_stack_is_rated_five_out_of_five(self):
        for tech in about_me_data.main_stack:
            self.assertEqual(skill_level_map()[tech], 5)

    def test_the_main_stack_includes_bedrock_and_llms(self):
        self.assertIn("Bedrock", about_me_data.main_stack)
        self.assertIn("LLMs", about_me_data.main_stack)

    def test_csharp_and_node_are_top_rated(self):
        self.assertEqual(skill_level_map()["C#"], 5)
        self.assertEqual(skill_level_map()["Node.js"], 5)



    def test_the_skill_levels_split_evenly_into_two_columns(self):
        self.assertEqual(len(about_me_data.skill_levels) % 2, 0)

    def test_every_skill_level_belongs_to_a_known_category(self):
        known = {"Languages", "Frontend", "Backend", "Cloud & DevOps", "Data", "AI"}
        for skill in about_me_data.skill_levels:
            self.assertIn(skill.category, known, skill.name)

    def test_the_skill_levels_stay_a_short_list(self):
        self.assertLessEqual(len(about_me_data.skill_levels), 30)


class TheWorkHistoryHoldsTogether(unittest.TestCase):
    """Inde follows the career from the first job to today and never loses the thread."""

    def test_career_dates_run_forward(self):
        for project in projects_data:
            if project.start and project.end:
                self.assertLessEqual(project.start, project.end)

    def test_only_the_current_job_is_still_open(self):
        # the career log tags the newest commit as HEAD, so no older job may claim "present"
        for project in projects_data[1:]:
            if project.start:
                self.assertIsNotNone(project.end)

    def test_a_date_written_out_in_words_is_asked_to_use_a_year_or_a_month(self):
        with self.assertRaises(ValueError):
            Project(title="Claire and Inde's first date", description="", url="", technologies=[], start="March 2021")

    def test_every_role_has_bullets_or_a_case_study(self):
        # the resume lists a role's own bullets and its case studies, so every role needs at least one of them
        studied = {study.company for study in case_studies_data}
        for project in projects_data:
            self.assertTrue(project.highlights or project.title in studied, project.title)

    def test_no_bullet_repeats_a_case_study(self):
        summaries = " ".join(f"{study.title} {study.summary} {study.outcome}" for study in case_studies_data).lower()
        for project in projects_data:
            for bullet in project.highlights:
                self.assertNotIn(bullet.lower()[:40], summaries)

    def test_resume_bullets_stay_one_line_long(self):
        for project in projects_data:
            for bullet in project.highlights:
                self.assertLessEqual(len(bullet), 120, bullet)
                self.assertFalse(bullet.endswith("."), bullet)

    def test_every_role_has_a_name(self):
        for project in projects_data:
            for role in project.roles:
                self.assertTrue(role.strip())

    def test_featured_roles_come_before_the_earlier_ones(self):
        flags = [project.featured for project in projects_data]
        self.assertEqual(flags, sorted(flags, reverse=True))
        self.assertTrue(projects_data[0].featured)

    def test_each_role_lists_at_most_sixteen_tools(self):
        for project in projects_data:
            self.assertLessEqual(len(project.technologies), 16)

    def test_psl_names_the_products_it_runs(self):
        psl = " ".join(projects_data[0].highlights)
        for product in ["FirstWord", "DGPL", "MEC", "AMI"]:
            self.assertIn(product, psl)

    def test_every_job_says_where_it_happened(self):
        # the map on the frontend draws one stop per city, so a job without one would fall off it
        for project in projects_data:
            self.assertTrue(project.location, project.title)

    def test_hisense_tells_more_than_the_website(self):
        hisense = next(project for project in projects_data if project.title == "Hisense")
        self.assertGreater(len(hisense.highlights), 1)

    def test_the_remote_job_is_the_only_one_marked_remote(self):
        remote = [project.title for project in projects_data if project.work_mode == "Remote"]
        self.assertEqual(remote, ["PSL Group"])

    def test_umbrella_carries_no_note(self):
        umbrella = next(project for project in projects_data if project.title == "Umbrella Seguros")
        self.assertIsNone(umbrella.note)


class TheCaseStudiesTellTheWholeStory(unittest.TestCase):
    """Every case study gets a beginning, a middle and a happy ending."""

    def test_every_case_study_names_a_company_from_the_work_history(self):
        companies = {project.title for project in projects_data}
        for study in case_studies_data:
            self.assertIn(study.company, companies)

    def test_case_study_slugs_are_unique_and_url_safe(self):
        slugs = [study.slug for study in case_studies_data]
        self.assertEqual(len(slugs), len(set(slugs)))
        for slug in slugs:
            self.assertRegex(slug, r"^[a-z0-9-]+$")

    def test_case_studies_only_use_tools_with_a_skill_level(self):
        tools = {skill.name for skill in about_me_data.skill_levels}
        for study in case_studies_data:
            for tech in study.technologies:
                self.assertIn(tech, tools)

    def test_every_case_study_tells_its_challenge_approach_and_outcome(self):
        for study in case_studies_data:
            self.assertTrue(study.challenge and study.approach and study.outcome, study.slug)


class TheCredentialsAreInOrder(unittest.TestCase):
    """The diploma and the certifications, framed and hung where everyone can see them."""

    def test_education_names_the_degree_in_english_and_spanish(self):
        school = about_me_data.education[0]
        self.assertEqual(school.school, "Instituto Tecnológico de Tijuana")
        self.assertIn("Computer Systems Engineering", school.degree)
        self.assertEqual(school.original_name, "Ingeniería en Sistemas Computacionales")

    def test_expertise_names_skills_rather_than_tools(self):
        # profile.json prints this, and the tools already have the skill bars
        self.assertTrue(about_me_data.expertise)
        tools = {skill.name for skill in about_me_data.skill_levels}
        for area in about_me_data.expertise:
            self.assertNotIn(area, tools)

    def test_every_certification_says_what_it_covers(self):
        for cert in about_me_data.certifications:
            self.assertTrue(cert.description, cert.name)

    def test_both_aws_certifications_are_listed(self):
        names = [cert.name for cert in about_me_data.certifications]
        self.assertEqual(len(names), 2)
        self.assertTrue(all(name.startswith("AWS Certified") for name in names))


class TheWayInAndTheWayToReachOut(unittest.TestCase):
    """The navbar leads visitors around and the contact card helps them say hello."""

    def test_every_nav_item_points_at_a_section(self):
        for item in navbar_data:
            self.assertRegex(item.url, r"^/#[a-z]+$")

    def test_navbar_lists_only_the_sections_the_page_renders(self):
        self.assertEqual([item.url for item in navbar_data], ["/#home", "/#about", "/#work", "/#skills", "/#github", "/#contact"])

    def test_contact_uses_the_personal_domain_email(self):
        self.assertEqual(contact_info_data.email, "contact@cristophercervantes.com")

    def test_mailto_points_at_the_same_email(self):
        self.assertEqual(contact_info_data.mailto, f"mailto:{contact_info_data.email}")

    def test_contact_lists_only_professional_socials(self):
        names = [social.name for social in contact_info_data.socials]
        self.assertEqual(names, ["LinkedIn", "GitHub", "Instagram"])

    def test_github_points_at_the_personal_profile(self):
        github = next(social for social in contact_info_data.socials if social.name == "GitHub")
        self.assertEqual(github.url, "https://github.com/thecristopher")


class TheWorkEndpointsServeTheStory(unittest.TestCase):
    """Malenia asks the API for the work, and it arrives exactly as written."""

    def setUp(self):
        main._hits.clear()

    def test_case_studies_arrive_in_the_order_they_were_written(self):
        body = client.get("/case-studies").json()
        self.assertEqual([study["slug"] for study in body], [study.slug for study in case_studies_data])

    def test_projects_arrive_with_their_resume_bullets(self):
        body = client.get("/projects").json()
        self.assertEqual(body[0]["highlights"], projects_data[0].highlights)




class MaleniaKeepsTheGates(unittest.TestCase):
    """Malenia watches over the API so every visitor gets a calm, fair visit."""

    def setUp(self):
        main._hits.clear()

    def tearDown(self):
        # leave the next test a fresh allowance
        main._hits.clear()

    def test_every_response_arrives_with_its_security_headers(self):
        headers = client.get("/").headers
        for header, value in main.SECURITY_HEADERS.items():
            self.assertEqual(headers[header], value)

    def test_cors_lets_the_site_read_and_nothing_more(self):
        response = client.options(
            "/projects",
            headers={"Origin": "https://cristophercervantes.com", "Access-Control-Request-Method": "POST"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("access-control-allow-credentials", client.get("/", headers={"Origin": "https://cristophercervantes.com"}).headers)

    def test_cors_politely_ignores_wesker_and_other_unknown_origins(self):
        headers = client.get("/", headers={"Origin": "https://wesker.example"}).headers
        self.assertNotIn("access-control-allow-origin", headers)

    def test_an_eager_visitor_is_asked_to_wait_a_moment(self):
        for _ in range(main.RATE_LIMIT_REQUESTS):
            self.assertEqual(client.get("/").status_code, 200)
        response = client.get("/")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["Retry-After"], str(main.RATE_LIMIT_WINDOW_SECONDS))

    def test_rate_limit_replies_are_readable_by_the_portfolio(self):
        origin = "https://cristophercervantes.com"
        for _ in range(main.RATE_LIMIT_REQUESTS):
            client.get("/")
        response = client.get("/about", headers={"Origin": origin})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["access-control-allow-origin"], origin)
        self.assertEqual(response.headers["access-control-expose-headers"], "Retry-After")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn("access-control-allow-origin", client.get("/", headers={"Origin": "https://example.com"}).headers)

    def test_metadata_can_be_cached_without_mixing_origins(self):
        response = client.get("/about")
        self.assertIn("max-age=300", response.headers["cache-control"])
        self.assertIn("Origin", response.headers["vary"])
        self.assertEqual(client.get("/not-found").headers["cache-control"], "no-store")

    def test_rate_limit_state_stays_bounded(self):
        for index in range(main.MAX_TRACKED_CLIENTS):
            self.assertFalse(main.is_rate_limited(str(index), now=0))
        self.assertTrue(main.is_rate_limited("new-client", now=1))
        self.assertEqual(len(main._hits), main.MAX_TRACKED_CLIENTS)
        self.assertFalse(main.is_rate_limited("new-client", now=61))
        self.assertEqual(len(main._hits), 1)

    def test_inde_keeps_their_own_allowance_after_claire_uses_hers(self):
        for _ in range(main.RATE_LIMIT_REQUESTS):
            client.get("/", headers={"X-Forwarded-For": CLAIRE_IP})
        self.assertEqual(client.get("/", headers={"X-Forwarded-For": INDE_IP}).status_code, 200)

    def test_claire_is_still_recognized_behind_a_borrowed_forwarded_for(self):
        for index in range(main.RATE_LIMIT_REQUESTS):
            client.get("/", headers={"X-Forwarded-For": f"10.0.0.{index}, {CLAIRE_IP}"})
        self.assertEqual(client.get("/", headers={"X-Forwarded-For": f"9.9.9.9, {CLAIRE_IP}"}).status_code, 429)

    def test_malenia_gets_a_fresh_allowance_once_the_window_passes(self):
        self.assertFalse(main.is_rate_limited(MALENIA_IP, now=0))
        for _ in range(main.RATE_LIMIT_REQUESTS):
            main.is_rate_limited(MALENIA_IP, now=1)
        self.assertFalse(main.is_rate_limited(MALENIA_IP, now=main.RATE_LIMIT_WINDOW_SECONDS + 1))


if __name__ == "__main__":
    unittest.main()
