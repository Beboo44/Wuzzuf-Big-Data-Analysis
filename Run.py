
from webcrawling.webcrawling.spiders.quotes_spider import run_scraper
from cleaning.pipeline import run_cleaning
import os

#run_scraper()
# run preprocessing first
run_cleaning()
# then start streamlit
os.system("streamlit run WebBrowser/app.py")