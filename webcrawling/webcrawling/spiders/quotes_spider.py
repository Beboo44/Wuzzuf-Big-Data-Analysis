import scrapy
import json
import re
from scrapy.spiders import CrawlSpider, Rule
from scrapy.linkextractors import LinkExtractor


class WuzzufSpider(CrawlSpider):
    """
    CrawlSpider to extract job data from Wuzzuf.
    Navigates through job listings and pagination to parse detailed job attributes
    from the embedded initialStoreState JSON.
    """
    name = "mycrawler"
    allowed_domains = ["wuzzuf.net"]

    custom_settings = {
        'ROBOTSTXT_OBEY': False,
        # Maintain a delay to respect server resources and prevent IP rate-limiting
        'DOWNLOAD_DELAY': 1,
    }

    start_urls = [
        "https://wuzzuf.net/search/jobs?filters%5Broles%5D%5B0%5D=IT%2FSoftware%20Development"
    ]

    rules = (
        # Rule 1: Extract individual job detail pages and parse them via 'parse_job'
        Rule(LinkExtractor(allow=r'/jobs/p/'), callback='parse_job', follow=False),

        # Rule 2: Follow pagination links to ensure full coverage of the search results
        Rule(LinkExtractor(allow=r'start=\d+'), follow=True),
    )

    def parse_job(self, response):
        """
        Parses the job detail page by locating the Redux-style initial state
        embedded within a script tag.
        """
        html = response.text
        # Locate the JSON object assigned to Wuzzuf.initialStoreState using regex
        match = re.search(r'Wuzzuf\.initialStoreState\s*=\s*(\{.*?\});\s*\n', html, re.DOTALL)

        if not match:
            self.logger.warning(f"Could not find JSON state in {response.url}")
            return

        try:
            store = json.loads(match.group(1))
        except json.JSONDecodeError:
            self.logger.warning(f"Failed to parse JSON in {response.url}")
            return

        # Access normalized entities from the store
        jobs = store.get("entities", {}).get("job", {}).get("collection", {})
        companies = store.get("entities", {}).get("company", {}).get("collection", {})

        if not jobs:
            return

        # Detail pages typically contain exactly one job entity in the collection
        job_id = list(jobs.keys())[0]
        job = jobs.get(job_id, {})
        attrs = job.get("attributes", {})

        # --- Extraction: Company Data ---
        # Handle cases where relationships or company objects may be null
        relationships = job.get("relationships") or {}
        company_root = relationships.get("company") or {}
        company_data = company_root.get("data") or {}
        company_id = company_data.get("id")

        # Cross-reference the company ID with the companies entity collection
        company_attrs = companies.get(str(company_id), {}).get("attributes", {}) if company_id else {}
        company_name = company_attrs.get("name", "N/A")

        # --- Location Data ---
        loc = attrs.get("location") or {}
        city = (loc.get("city") or {}).get("name", "")
        area = (loc.get("area") or {}).get("name", "")
        country = (loc.get("country") or {}).get("name", "")
        location = ", ".join(filter(None, [area, city, country])) or "N/A"

        # --- Extraction: Job Characteristics ---
        work_types = [wt.get("displayedName", "") for wt in attrs.get("workTypes", [])]
        work_setting = attrs.get("workplaceArrangement", {}).get("displayedName", "N/A")

        # --- Extraction: Experience Requirements ---
        exp = attrs.get("workExperienceYears", {})
        exp_min = exp.get("min")
        exp_max = exp.get("max")
        if exp_min is not None and exp_max is not None:
            experience = [exp_min,exp_max]
        elif exp_min is not None:
            experience = [exp_min,100]
        elif exp_max is not None:
            experience = [0,exp_max]
        else:
            experience = "N/A"

        # --- Extraction: Career and Education ---
        career_level = attrs.get("careerLevel", {})
        career_level_str = career_level.get("name", "N/A")
        career_hint = career_level.get("hint", "")
        if career_hint:
            career_level_str = f"{career_level_str} ({career_hint})"

        education = attrs.get("candidatePreferences", {}).get("educationLevel", {}).get("name", "N/A")

        # --- Extraction: Compensation ---
        salary_data = attrs.get("salary", {})
        if salary_data.get("hideSalary") or not salary_data.get("isPaid"):
            salary = "N/A"
        elif salary_data.get("min") and salary_data.get("max"):
            currency = salary_data.get("currency", {}).get("code", "")
            period = salary_data.get("period", {}).get("name", "")
            salary = f"{salary_data['min']} to {salary_data['max']} {currency} {period}".strip()
            extra = salary_data.get("additionalDetails", "")
            if extra:
                salary += f", {extra}"
        else:
            salary = "N/A"

        # --- Extraction: Skills and Metadata ---
        skills = [kw.get("name", "") for kw in attrs.get("keywords", [])]

        # Helper function to strip HTML tags from description fields
        def _clean_html(html_str):
            if not html_str:
                return ""
            return re.sub(r'<[^>]+>', ' ', html_str).strip()

        yield {
            "Job Title": attrs.get("title", "N/A"),
            "Company Name": company_name,
            "Location": location,
            "Work Type": ", ".join(work_types) if work_types else "N/A",
            "Work Setting": work_setting,
            "Experience Needed": experience,
            "Career Level": career_level_str,
            "Education Level": education,
            "Salary": salary,
            "Skills & Tools": skills,
            "Job Description": _clean_html(attrs.get("description", "")),
            "Job Requirements": _clean_html(attrs.get("requirements", "")),
            "Posted At": attrs.get("postedAt", ""),
            "url": response.url,
        }