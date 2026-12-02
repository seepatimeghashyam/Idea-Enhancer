#!/usr/bin/env python3
"""
Collect real records from live APIs to build a substantial hybrid dataset.
Uses OpenAlex, GitHub, Semantic Scholar, arXiv, CrossRef to fetch thousands of real engineering papers/repos.
"""

from __future__ import annotations

import asyncio
import csv
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import httpx

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

OUTPUT_PATH = Path("data/hybrid_local_real.csv")
TARGET_RECORDS = 3000

# Engineering search queries to get diverse coverage
ENGINEERING_QUERIES = [
    # IoT / Embedded
    "IoT sensor network ESP32 Arduino Raspberry Pi",
    "embedded systems microcontroller firmware RTOS",
    "LoRaWAN wireless sensor network low power",
    "MQTT IoT protocol message queuing",
    "Bluetooth Low Energy BLE mesh networking",
    "Zigbee home automation industrial IoT",
    "NB-IoT cellular IoT narrowband",
    "edge computing IoT gateway",

    # Computer Vision / AI
    "convolutional neural network CNN image classification",
    "YOLO object detection real-time",
    "MobileNet edge deployment TensorFlow Lite",
    "OpenCV computer vision embedded",
    "plant disease detection agriculture computer vision",
    "medical imaging diagnosis deep learning",
    "autonomous vehicle perception camera LiDAR",
    "face recognition biometric authentication",

    # Robotics / Autonomous Systems
    "ROS robot operating system navigation SLAM",
    "autonomous mobile robot path planning",
    "manipulator arm inverse kinematics control",
    "drone UAV quadcopter flight control",
    "swarm robotics multi-agent coordination",
    "reinforcement learning robotics simulation",

    # Power Electronics / Energy
    "MPPT solar charge controller perturb observe",
    "DC-DC converter buck boost flyback",
    "inverter grid-tied renewable energy",
    "battery management system BMS LiFePO4",
    "field oriented control FOC BLDC motor",
    "power factor correction PFC",

    # FPGA / VLSI / Hardware
    "FPGA Verilog VHDL high-level synthesis",
    "ASIC design flow physical verification",
    "RISC-V processor implementation FPGA",
    "hardware accelerator CNN inference",
    "PUF physical unclonable function security",

    # Communications / Networking
    "5G NR new radio massive MIMO",
    "OFDM modulation wireless communication",
    "software defined radio SDR GNU Radio",
    "LoRa long range wide area network",
    "visible light communication LiFi",

    # Biomedical / Wearable
    "wearable ECG heart rate monitoring",
    "PPG pulse oximetry SpO2",
    "EMG gesture recognition prosthetic control",
    "EEG brain computer interface BCI",
    "implantable medical device telemetry",

    # Structural / Civil
    "structural health monitoring bridge vibration",
    "MEMS accelerometer modal analysis",
    "fiber optic sensing distributed strain",
    "digital twin infrastructure monitoring",

    # Manufacturing / Industry 4.0
    "predictive maintenance vibration analysis",
    "digital twin manufacturing simulation",
    "OPC UA industrial communication protocol",
    "PLC SCADA industrial automation",

    # Blockchain / Security
    "blockchain supply chain traceability",
    "smart contract Ethereum Solidity security",
    "zero knowledge proof ZK-SNARK",
    "hardware security module HSM",

    # Quantum / Emerging
    "quantum computing Qiskit variational algorithm",
    "quantum key distribution QKD cryptography",
    "neuromorphic computing spiking neural network",
]


class RealDataCollector:
    def __init__(self):
        self.client: Optional[httpx.AsyncClient] = None
        self.collected: List[Dict] = []
        self.seen_ids: Set[str] = set()
        self.semantic_scholar_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
        self.github_token = os.getenv("GITHUB_TOKEN")
        self.core_key = os.getenv("CORE_API_KEY")

    async def __aenter__(self):
        timeout = httpx.Timeout(connect=10.0, read=30.0, write=10.0, pool=5.0)
        limits = httpx.Limits(max_connections=5, max_keepalive_connections=2)
        self.client = httpx.AsyncClient(timeout=timeout, limits=limits, follow_redirects=False)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.client:
            await self.client.aclose()

    def _make_id(self, provider: str, provider_id: str) -> str:
        return hashlib.sha256(f"{provider}:{provider_id}".encode()).hexdigest()[:24]

    def _clean(self, text: Optional[str], limit: int = 12000) -> Optional[str]:
        if not text:
            return None
        text = " ".join(text.split())
        return text[:limit] or None

    async def collect_openalex(self, query: str, limit: int = 50) -> List[Dict]:
        """Collect from OpenAlex."""
        records = []
        try:
            params = {
                "search": query[:512],
                "per-page": min(limit, 200),
                "select": "id,doi,display_name,publication_year,publication_date,authorships,primary_location,best_oa_location,open_access,cited_by_count,type,abstract_inverted_index"
            }
            resp = await self.client.get("https://api.openalex.org/works", params=params, headers={"User-Agent": "IdeaEnhancer/1.0"})
            resp.raise_for_status()
            data = resp.json()
            
            for item in data.get("results", []):
                if not isinstance(item, dict):
                    continue
                provider_id = self._clean(item.get("id"), 512)
                title = self._clean(item.get("display_name"), 2000)
                if not provider_id or not title:
                    continue
                
                # Reconstruct abstract
                abstract = ""
                inv_index = item.get("abstract_inverted_index")
                if isinstance(inv_index, dict):
                    positions = {}
                    for word, idx_list in inv_index.items():
                        if isinstance(idx_list, list):
                            for idx in idx_list:
                                if isinstance(idx, int) and 0 <= idx < 100000:
                                    positions[idx] = word
                    abstract = " ".join(positions[i] for i in sorted(positions))
                
                location = item.get("best_oa_location") or item.get("primary_location") or {}
                source_url = location.get("landing_page_url") or item.get("doi") or provider_id
                
                authors = []
                for auth in item.get("authorships", [])[:10]:
                    if isinstance(auth, dict) and isinstance(auth.get("author"), dict):
                        name = self._clean(auth["author"].get("display_name"), 300)
                        if name:
                            authors.append(name)
                
                record_id = self._make_id("openalex", provider_id)
                if record_id in self.seen_ids:
                    continue
                self.seen_ids.add(record_id)
                
                records.append({
                    "project_id": record_id,
                    "title": title,
                    "abstract": self._clean(abstract) or "No abstract available",
                    "tech_stack": None,
                    "domain": "Research Paper",
                    "source_type": "research_paper",
                    "source_url": source_url,
                    "year": str(item.get("publication_year")) if isinstance(item.get("publication_year"), int) else None,
                    "verification_status": "verified",
                    "citations": item.get("cited_by_count") if isinstance(item.get("cited_by_count"), int) else None,
                    "stars": None,
                    "source_provider": "openalex",
                    "doi": self._clean(item.get("doi"), 512),
                    "authors": "|".join(authors) if authors else None,
                    "venue": self._clean(location.get("source", {}).get("display_name"), 500) if isinstance(location.get("source"), dict) else None,
                })
        except Exception as e:
            logger.warning(f"OpenAlex query '{query}' failed: {e}")
        return records

    async def collect_github(self, query: str, limit: int = 30) -> List[Dict]:
        """Collect from GitHub."""
        records = []
        try:
            # Extract key terms for GitHub search
            terms = [w for w in query.lower().split() if len(w) > 2 and w not in {"the", "and", "for", "with", "using", "based", "system", "project"}][:8]
            gh_query = " ".join(terms) + " in:name,description,readme stars:>10"
            
            headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
            if self.github_token:
                headers["Authorization"] = f"Bearer {self.github_token}"
            
            params = {"q": gh_query, "per_page": min(limit, 100), "sort": "stars", "order": "desc"}
            resp = await self.client.get("https://api.github.com/search/repositories", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            
            for item in data.get("items", []):
                if not isinstance(item, dict):
                    continue
                provider_id = str(item.get("id"))
                title = self._clean(item.get("full_name") or item.get("name"), 2000)
                if not provider_id or not title:
                    continue
                
                description = self._clean(item.get("description"), 12000)
                language = self._clean(item.get("language"), 100)
                stars = item.get("stargazers_count") if isinstance(item.get("stargazers_count"), int) else None
                
                record_id = self._make_id("github", provider_id)
                if record_id in self.seen_ids:
                    continue
                self.seen_ids.add(record_id)
                
                records.append({
                    "project_id": record_id,
                    "title": title,
                    "abstract": description or f"GitHub repository: {title}",
                    "tech_stack": language,
                    "domain": "Open-Source Repository",
                    "source_type": "open_source_repository",
                    "source_url": item.get("html_url"),
                    "year": str(item.get("created_at", "")[:4]) if item.get("created_at") else None,
                    "verification_status": "verified",
                    "citations": None,
                    "stars": stars,
                    "source_provider": "github",
                    "doi": None,
                    "authors": item.get("owner", {}).get("login") if isinstance(item.get("owner"), dict) else None,
                    "venue": None,
                })
        except Exception as e:
            logger.warning(f"GitHub query '{query}' failed: {e}")
        return records

    async def collect_semantic_scholar(self, query: str, limit: int = 50) -> List[Dict]:
        """Collect from Semantic Scholar."""
        records = []
        if not self.semantic_scholar_key:
            logger.info("Semantic Scholar API key not set, skipping")
            return records
        
        try:
            params = {
                "query": query[:512],
                "limit": min(limit, 100),
                "fields": "paperId,title,abstract,venue,year,publicationTypes,citationCount,influentialCitationCount,authors,externalIds,url,openAccessPdf"
            }
            headers = {"User-Agent": "IdeaEnhancer/1.0", "x-api-key": self.semantic_scholar_key}
            resp = await self.client.get("https://api.semanticscholar.org/graph/v1/paper/search", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            
            for paper in data.get("data", []):
                if not isinstance(paper, dict):
                    continue
                provider_id = self._clean(paper.get("paperId"), 512)
                title = self._clean(paper.get("title"), 2000)
                if not provider_id or not title:
                    continue
                
                record_id = self._make_id("semantic_scholar", provider_id)
                if record_id in self.seen_ids:
                    continue
                self.seen_ids.add(record_id)
                
                authors = []
                for author in paper.get("authors", [])[:10]:
                    if isinstance(author, dict):
                        name = self._clean(author.get("name"), 300)
                        if name:
                            authors.append(name)
                
                doi = None
                external_ids = paper.get("externalIds", {})
                if isinstance(external_ids, dict):
                    doi = self._clean(external_ids.get("DOI"), 512)
                
                records.append({
                    "project_id": record_id,
                    "title": title,
                    "abstract": self._clean(paper.get("abstract"), 12000) or "No abstract available",
                    "tech_stack": None,
                    "domain": "Research Paper",
                    "source_type": "research_paper",
                    "source_url": paper.get("url") or (f"https://doi.org/{doi}" if doi else f"https://www.semanticscholar.org/paper/{provider_id}"),
                    "year": str(paper.get("year")) if isinstance(paper.get("year"), int) else None,
                    "verification_status": "verified",
                    "citations": paper.get("citationCount") if isinstance(paper.get("citationCount"), int) else None,
                    "stars": paper.get("influentialCitationCount") if isinstance(paper.get("influentialCitationCount"), int) else None,
                    "source_provider": "semantic_scholar",
                    "doi": doi,
                    "authors": "|".join(authors) if authors else None,
                    "venue": self._clean(paper.get("venue"), 500),
                })
        except Exception as e:
            logger.warning(f"Semantic Scholar query '{query}' failed: {e}")
        return records

    async def collect_arxiv(self, query: str, limit: int = 50) -> List[Dict]:
        """Collect from arXiv."""
        records = []
        try:
            import xml.etree.ElementTree as ET
            params = {
                "search_query": f"all:{query[:300]}",
                "start": 0,
                "max_results": min(limit, 200),
                "sortBy": "relevance",
                "sortOrder": "descending"
            }
            resp = await self.client.get("http://export.arxiv.org/api/query", params=params, timeout=30.0)
            resp.raise_for_status()
            
            root = ET.fromstring(resp.text)
            ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
            
            for entry in root.findall("atom:entry", ns)[:limit]:
                id_elem = entry.find("atom:id", {"atom": "http://www.w3.org/2005/Atom"})
                if id_elem is None or not id_elem.text:
                    continue
                arxiv_url = id_elem.text.strip()
                arxiv_id = arxiv_url.split("/")[-1].split("v")[0]
                
                record_id = self._make_id("arxiv", arxiv_id)
                if record_id in self.seen_ids:
                    continue
                self.seen_ids.add(record_id)
                
                title_elem = entry.find("atom:title", {"atom": "http://www.w3.org/2005/Atom"})
                title = self._clean(title_elem.text, 2000) if title_elem is not None and title_elem.text else None
                if not title:
                    continue
                
                summary_elem = entry.find("atom:summary", {"atom": "http://www.w3.org/2005/Atom"})
                abstract = self._clean(summary_elem.text, 12000) if summary_elem is not None and summary_elem.text else ""
                
                published_elem = entry.find("atom:published", {"atom": "http://www.w3.org/2005/Atom"})
                year = None
                if published_elem is not None and published_elem.text:
                    try:
                        year = int(published_elem.text[:4])
                    except (ValueError, TypeError):
                        pass
                
                authors = []
                for author_elem in entry.findall("atom:author", {"atom": "http://www.w3.org/2005/Atom"})[:10]:
                    name_elem = author_elem.find("atom:name", {"atom": "http://www.w3.org/2005/Atom"})
                    if name_elem is not None and name_elem.text:
                        name = self._clean(name_elem.text, 300)
                        if name:
                            authors.append(name)
                
                categories = []
                for cat_elem in entry.findall("arxiv:primary_category", {"arxiv": "http://arxiv.org/schemas/atom"}):
                    term = cat_elem.get("term")
                    if term:
                        categories.append(term)
                
                records.append({
                    "project_id": record_id,
                    "title": title,
                    "abstract": abstract or "No abstract available",
                    "tech_stack": None,
                    "domain": "Preprint / Research Paper",
                    "source_type": "research_paper",
                    "source_url": f"https://arxiv.org/abs/{arxiv_id}",
                    "year": str(year) if year else None,
                    "verification_status": "verified",
                    "citations": None,
                    "stars": None,
                    "source_provider": "arxiv",
                    "doi": None,
                    "authors": "|".join(authors) if authors else None,
                    "venue": "arXiv: " + ", ".join(categories[:3]) if categories else "arXiv",
                })
        except Exception as e:
            logger.warning(f"arXiv query '{query}' failed: {e}")
        return records

    async def collect_crossref(self, query: str, limit: int = 50) -> List[Dict]:
        """Collect from CrossRef."""
        records = []
        try:
            params = {
                "query": query[:512],
                "rows": min(limit, 100),
                "select": "DOI,title,abstract,author,container-title,issued,type,publisher,URL,is-referenced-by-count,subject"
            }
            headers = {"User-Agent": "IdeaEnhancer/1.0 (student research; mailto:student@example.edu)"}
            resp = await self.client.get("https://api.crossref.org/works", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            
            for item in data.get("message", {}).get("items", []):
                if not isinstance(item, dict):
                    continue
                doi = self._clean(item.get("DOI"), 512)
                title_list = item.get("title", [])
                title = self._clean(title_list[0] if title_list else None, 2000)
                if not doi or not title:
                    continue
                
                record_id = self._make_id("crossref", doi.replace("/", "_"))
                if record_id in self.seen_ids:
                    continue
                self.seen_ids.add(record_id)
                
                authors = []
                for author in item.get("author", [])[:10]:
                    if isinstance(author, dict):
                        given = self._clean(author.get("given"), 200)
                        family = self._clean(author.get("family"), 200)
                        if given or family:
                            authors.append(f"{given} {family}".strip())
                
                issued = item.get("issued", {})
                year = None
                if "date-parts" in issued and issued["date-parts"]:
                    parts = issued["date-parts"][0]
                    if parts and isinstance(parts[0], int):
                        year = parts[0]
                
                records.append({
                    "project_id": record_id,
                    "title": title,
                    "abstract": self._clean(item.get("abstract"), 12000) or "No abstract available",
                    "tech_stack": None,
                    "domain": "Research Paper",
                    "source_type": "research_paper",
                    "source_url": item.get("URL") or f"https://doi.org/{doi}",
                    "year": str(year) if year else None,
                    "verification_status": "verified",
                    "citations": item.get("is-referenced-by-count") if isinstance(item.get("is-referenced-by-count"), int) else None,
                    "stars": None,
                    "source_provider": "crossref",
                    "doi": doi,
                    "authors": "|".join(authors) if authors else None,
                    "venue": self._clean(item.get("container-title", [None])[0], 500) if item.get("container-title") else None,
                })
        except Exception as e:
            logger.warning(f"CrossRef query '{query}' failed: {e}")
        return records

    async def collect_core(self, query: str, limit: int = 50) -> List[Dict]:
        """Collect from CORE."""
        records = []
        if not self.core_key:
            return records
        
        try:
            params = {"q": query[:512], "limit": min(limit, 100), "scroll": "false"}
            headers = {"User-Agent": "IdeaEnhancer/1.0", "Authorization": f"Bearer {self.core_key}"}
            resp = await self.client.get("https://api.core.ac.uk/v3/search/works", params=params, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            
            for paper in data.get("results", [])[:limit]:
                if not isinstance(paper, dict):
                    continue
                core_id = self._clean(paper.get("id"), 512)
                title = self._clean(paper.get("title"), 2000)
                if not core_id or not title:
                    continue
                
                record_id = self._make_id("core", core_id)
                if record_id in self.seen_ids:
                    continue
                self.seen_ids.add(record_id)
                
                authors = []
                for author in paper.get("authors", [])[:10]:
                    if isinstance(author, dict):
                        name = self._clean(author.get("name"), 300)
                        if name:
                            authors.append(name)
                    elif isinstance(author, str):
                        name = self._clean(author, 300)
                        if name:
                            authors.append(name)
                
                year = None
                if "yearPublished" in paper and paper["yearPublished"]:
                    try:
                        year = int(paper["yearPublished"])
                    except (ValueError, TypeError):
                        pass
                
                records.append({
                    "project_id": record_id,
                    "title": title,
                    "abstract": self._clean(paper.get("abstract"), 12000) or "No abstract available",
                    "tech_stack": None,
                    "domain": "Open Access Paper",
                    "source_type": "research_paper",
                    "source_url": paper.get("downloadUrl") or paper.get("sourceFulltextUrl") or paper.get("url"),
                    "year": str(year) if year else None,
                    "verification_status": "verified",
                    "citations": None,
                    "stars": None,
                    "source_provider": "core",
                    "doi": self._clean(paper.get("doi"), 512),
                    "authors": "|".join(authors) if authors else None,
                    "venue": self._clean(paper.get("publisher"), 500),
                })
        except Exception as e:
            logger.warning(f"CORE query '{query}' failed: {e}")
        return records

    async def collect_all(self):
        """Collect from all sources for all queries."""
        all_records = []
        
        for i, query in enumerate(ENGINEERING_QUERIES):
            logger.info(f"Query {i+1}/{len(ENGINEERING_QUERIES)}: {query[:60]}...")
            
            # Collect from all sources in parallel
            tasks = [
                self.collect_openalex(query, 30),
                self.collect_github(query, 20),
                self.collect_arxiv(query, 20),
                self.collect_crossref(query, 20),
            ]
            
            if self.semantic_scholar_key:
                tasks.append(self.collect_semantic_scholar(query, 20))
            if self.core_key:
                tasks.append(self.collect_core(query, 20))
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for result in results:
                if isinstance(result, list):
                    all_records.extend(result)
                elif isinstance(result, Exception):
                    logger.warning(f"Collection error: {result}")
            
            # Progress
            logger.info(f"  Collected {len(all_records)} total so far")
            
            # Rate limiting - be nice to APIs
            await asyncio.sleep(1.5)
            
            if len(all_records) >= TARGET_RECORDS:
                break
        
        # Deduplicate by title similarity
        unique_records = []
        seen_titles = set()
        for record in all_records:
            title_key = record["title"].lower().strip()[:100]
            if title_key not in seen_titles:
                seen_titles.add(title_key)
                unique_records.append(record)
        
        logger.info(f"Total unique records: {len(unique_records)}")
        return unique_records[:TARGET_RECORDS]


async def main():
    # Check for API keys
    keys = {
        "SEMANTIC_SCHOLAR_API_KEY": os.getenv("SEMANTIC_SCHOLAR_API_KEY"),
        "GITHUB_TOKEN": os.getenv("GITHUB_TOKEN"),
        "CORE_API_KEY": os.getenv("CORE_API_KEY"),
    }
    
    logger.info("API Keys configured:")
    for name, key in keys.items():
        logger.info(f"  {name}: {'SET' if key else 'NOT SET (optional)'}")
    
    if not any(keys.values()):
        logger.warning("No optional API keys set. Will use OpenAlex, GitHub (unauthenticated), arXiv, CrossRef only.")
    
    async with RealDataCollector() as collector:
        records = await collector.collect_all()
    
    if not records:
        logger.error("No records collected!")
        return
    
    # Write CSV
    fieldnames = [
        "project_id", "title", "abstract", "tech_stack", "domain",
        "source_type", "source_url", "year", "verification_status",
        "citations", "stars", "source_provider", "doi", "authors", "venue"
    ]
    
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(record)
    
    logger.info(f"✅ Written {len(records)} REAL records to {OUTPUT_PATH}")
    
    # Stats
    by_provider = {}
    by_type = {}
    by_year = {}
    for r in records:
        by_provider[r["source_provider"]] = by_provider.get(r["source_provider"], 0) + 1
        by_type[r["source_type"]] = by_type.get(r["source_type"], 0) + 1
        if r["year"]:
            by_year[r["year"]] = by_year.get(r["year"], 0) + 1
    
    logger.info(f"By provider: {by_provider}")
    logger.info(f"By type: {by_type}")
    logger.info(f"Year range: {min(by_year.keys()) if by_year else 'N/A'} - {max(by_year.keys()) if by_year else 'N/A'}")


if __name__ == "__main__":
    asyncio.run(main())