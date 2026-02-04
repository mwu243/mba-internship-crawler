from crawlers.base import BaseCrawler
from crawlers.gannon import GannonCrawler
from crawlers.indeed import IndeedCrawler
from crawlers.glassdoor import GlassdoorCrawler
from crawlers.wellfound import WellfoundCrawler
from crawlers.internlist import InternListCrawler
from crawlers.direct_vc import DirectVCCrawler
from crawlers.google_jobs import GoogleJobsCrawler
from crawlers.direct_pm import DirectPMCrawler
from crawlers.lever import LeverCrawler
from crawlers.greenhouse import GreenhouseCrawler
from crawlers.ashby import AshbyCrawler
from crawlers.workatastartup import WaaSCrawler
from crawlers.simplify import SimplifyCrawler
from crawlers.builtin import BuiltInCrawler

CRAWLER_REGISTRY: dict[str, type[BaseCrawler]] = {
    "gannon": GannonCrawler,
    "indeed": IndeedCrawler,
    "glassdoor": GlassdoorCrawler,
    "wellfound": WellfoundCrawler,
    "internlist": InternListCrawler,
    "direct_vc": DirectVCCrawler,
    "direct_pm": DirectPMCrawler,
    "google_jobs": GoogleJobsCrawler,
    "lever": LeverCrawler,
    "greenhouse": GreenhouseCrawler,
    "ashby": AshbyCrawler,
    "workatastartup": WaaSCrawler,
    "simplify": SimplifyCrawler,
    "builtin": BuiltInCrawler,
}
