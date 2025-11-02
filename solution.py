#!/usr/bin/env python3
# RFP Document Extractor - extracts structured info from HTML and PDF docs

import os
import json
import re
import PyPDF2
from bs4 import BeautifulSoup
from datetime import datetime
from typing import Dict, List, Any, Optional
import sys

class RFPExtractor:
    """Main class to extract RFP data from documents"""
    
    def __init__(self):
        self.results = {}
        
    def extract_from_html(self, html_file_path: str) -> Dict[str, Any]:
        """Extract data from HTML files"""
        try:
            with open(html_file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            
            soup = BeautifulSoup(content, 'html.parser')
            data = {}
            
            # Get all the field elements from the HTML
            field_elements = soup.find_all('div', class_='mets-field')
            for element in field_elements:
                label = element.find('span', class_='mets-field-label')
                if label:
                    label_text = label.get_text(strip=True)
                    value = element.find('div', class_='mets-field-body')
                    if value:
                        value_text = value.get_text(strip=True)
                        
                        # Map the fields we need
                        field_mapping = {
                            'Reference Number': 'BidNumber',
                            'Issuing Organization': 'Organization',
                            'Solicitation Type': 'BidSubmissionType',
                            'Solicitation Number': 'SolicitationNumber',
                            'Title': 'Title',
                            'Location': 'Location',
                            'Publication': 'PublicationDate',
                            'Closing Date': 'DueDate',
                            'Prebid Conference': 'PreBidMeeting',
                            'Questions Due By': 'QuestionsDueBy'
                        }
                        
                        for field_name, data_key in field_mapping.items():
                            if field_name in label_text:
                                data[data_key] = value_text
                                break
            
            # Get contact info if available
            contact_elements = soup.find_all('div', class_='mets-field mets-field-view no-label')
            contact_info = []
            for element in contact_elements:
                value = element.find('div', class_='mets-field-body')
                if value and value.get_text(strip=True):
                    contact_info.append(value.get_text(strip=True))
            
            if contact_info:
                data['ContactInfo'] = contact_info
            
            # Extract description
            desc_element = soup.find('span', id='descriptionText')
            if desc_element:
                data['Description'] = desc_element.get_text(strip=True)
            
            # Extract external URL
            url_element = soup.find('a', class_='mets-command-link')
            if url_element and url_element.get('href') and not url_element.get('href').startswith('#'):
                data['ExternalURL'] = url_element.get('href')
            
            return data
            
        except Exception as e:
            print(f"Error processing HTML file {html_file_path}: {str(e)}")
            return {}
    
    def extract_from_pdf(self, pdf_file_path: str) -> Dict[str, Any]:
        """Extract data from PDF files"""
        try:
            with open(pdf_file_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                text = ""
                for page in reader.pages:
                    text += page.extract_text()
            
            data = {}
            
            # Look for RFP numbers - there are different formats
            rfp_patterns = [
                r'RFP\s+([A-Z0-9-]+)',  # RFP followed by number
                r'Request\s+for\s+Proposal\s+([A-Z0-9-]+)',  # Full text
                r'Proposal\s+Number:\s*([A-Z0-9-]+)',  # With colon
                r'RFP\s+Number:\s*([A-Z0-9-]+)',  # RFP Number:
                r'JA-(\d+)',  # Dallas ISD format
                r'BPM(\d+)'   # Maryland format
            ]
            
            for pattern in rfp_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    data['RFPNumber'] = match.group(1)
                    break
            
            # Find dates - people write them differently
            date_patterns = [
                r'(\d{1,2}/\d{1,2}/\d{4})',  
                r'(\d{1,2}-\d{1,2}-\d{4})',  
                r'(\d{1,2}\.\d{1,2}\.\d{4})',  
                r'(\d{1,2}\s+[A-Z]{3}\s+\d{4})',  
                r'(\d{4}-\d{2}-\d{2})',  
                r'(\d{1,2}-[A-Z]{3}-\d{4})'  
            ]
            
            dates = []
            for pattern in date_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                dates.extend(matches)
            
            if dates:
                data['Dates'] = list(set(dates))[:10]  
            
            # Get emails and phone numbers
            email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            emails = re.findall(email_pattern, text)
            if emails:
                data['Emails'] = list(set(emails))  
            
            phone_patterns = [
                r'\(\d{3}\)\s*\d{3}-\d{4}', 
                r'\d{3}-\d{3}-\d{4}', 
                r'\d{3}\.\d{3}\.\d{4}',  
                r'\d{3}\s\d{3}\s\d{4}', 
                r'\(\d{3}\)\s*\d{3}\.\d{4}'  
            ]
            
            phones = []
            for pattern in phone_patterns:
                matches = re.findall(pattern, text)
                phones.extend(matches)
            
            if phones:
                data['PhoneNumbers'] = list(set(phones))  # Remove duplicates
            
            # Look for important terms in the text
            key_terms = [
                'Bid Bond', 'Performance Bond', 'Warranty', 'Delivery', 
                'Installation', 'Payment Terms', 'Contract Terms',
                'Bid Security', 'Performance Security', 'Liquidated Damages',
                'Force Majeure', 'Termination', 'Renewal', 'Extension',
                'Pre-bid Meeting', 'Site Visit', 'Technical Specifications',
                'Compliance', 'Certification', 'Insurance', 'Liability'
            ]
            
            found_terms = []
            text_lower = text.lower()
            for term in key_terms:
                if term.lower() in text_lower:
                    found_terms.append(term)
            
            if found_terms:
                data['KeyTerms'] = found_terms
            
            # Extract monetary amounts
            money_patterns = [
                r'\$[\d,]+(?:\.\d{2})?',
                r'USD\s*[\d,]+(?:\.\d{2})?',
                r'[\d,]+(?:\.\d{2})?\s*dollars?'
            ]
            
            amounts = []
            for pattern in money_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                amounts.extend(matches)
            
            if amounts:
                data['MonetaryAmounts'] = list(set(amounts))[:15]  # Remove duplicates and limit
            
            # Extract specific requirements
            requirements = []
            requirement_patterns = {
                'Bid Bond Required': r'bid\s+bond',
                'Performance Bond Required': r'performance\s+bond',
                'Warranty Required': r'warranty',
                'Insurance Required': r'insurance',
                'Certification Required': r'certification'
            }
            
            for req_name, pattern in requirement_patterns.items():
                if re.search(pattern, text, re.IGNORECASE):
                    requirements.append(req_name)
            
            if requirements:
                data['Requirements'] = requirements
            
            return data
            
        except Exception as e:
            print(f"Error processing PDF file {pdf_file_path}: {str(e)}")
            return {}
    
    def process_document(self, file_path: str) -> Dict[str, Any]:
        """Process a single document and extract information"""
        if file_path.endswith('.html'):
            return self.extract_from_html(file_path)
        elif file_path.endswith('.pdf'):
            return self.extract_from_pdf(file_path)
        else:
            print(f"Unsupported file format: {file_path}")
            return {}
    
    def process_bid_folder(self, folder_path: str, bid_name: str) -> Dict[str, Any]:
        """Process all documents in a bid folder with intelligent data merging"""
        bid_data = {
            'BidName': bid_name,
            'Documents': [],
            'ExtractedInformation': {},
            'ProcessingStats': {
                'TotalDocuments': 0,
                'HTMLDocuments': 0,
                'PDFDocuments': 0,
                'SuccessfulExtractions': 0
            }
        }
        
        if not os.path.exists(folder_path):
            print(f"Folder not found: {folder_path}")
            return bid_data
        
        for filename in os.listdir(folder_path):
            if filename.endswith(('.html', '.pdf')):
                file_path = os.path.join(folder_path, filename)
                print(f"Processing: {filename}")
                
                # Count document types
                bid_data['ProcessingStats']['TotalDocuments'] += 1
                if filename.endswith('.html'):
                    bid_data['ProcessingStats']['HTMLDocuments'] += 1
                else:
                    bid_data['ProcessingStats']['PDFDocuments'] += 1
                
                doc_data = self.process_document(file_path)
                if doc_data:
                    bid_data['ProcessingStats']['SuccessfulExtractions'] += 1
                else:
                    print(f"   Warning: No data extracted from {filename}")
                
                bid_data['Documents'].append({
                    'FileName': filename,
                    'FilePath': file_path,
                    'FileType': 'HTML' if filename.endswith('.html') else 'PDF',
                    'ExtractedData': doc_data,
                    'ExtractionTimestamp': datetime.now().isoformat()
                })
                
                # Merge the data we found
                for key, value in doc_data.items():
                        if key not in bid_data['ExtractedInformation']:
                            bid_data['ExtractedInformation'][key] = value
                        elif isinstance(value, list) and isinstance(bid_data['ExtractedInformation'][key], list):
                            # Merge lists without duplicates
                            existing = bid_data['ExtractedInformation'][key]
                            for item in value:
                                if item not in existing:
                                    existing.append(item)
                        elif isinstance(value, str) and isinstance(bid_data['ExtractedInformation'][key], str):
                            # Keep the longer/more detailed string
                            if len(value) > len(bid_data['ExtractedInformation'][key]):
                                bid_data['ExtractedInformation'][key] = value
        
        return bid_data
    
    def generate_final_structured_output(self, bid_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate the final structured output in the exact required format"""
        extracted = bid_data.get('ExtractedInformation', {})
        
        # Extract and process dates
        dates = extracted.get('Dates', [])
        publication_date = extracted.get('PublicationDate', 'N/A')
        due_date = extracted.get('DueDate', 'N/A')
        prebid_meeting = extracted.get('PreBidMeeting', 'N/A')
        questions_due = extracted.get('QuestionsDueBy', 'N/A')
        
        # Use dates from PDF if HTML dates are not available
        if publication_date == 'N/A' and dates:
            publication_date = dates[0] if dates else 'N/A'
        if due_date == 'N/A' and len(dates) > 1:
            due_date = dates[1] if len(dates) > 1 else 'N/A'
        
        # Put everything together in the final format
        structured_output = {
            'BidNumber': extracted.get('BidNumber', extracted.get('RFPNumber', extracted.get('SolicitationNumber', 'N/A'))),
            'Title': extracted.get('Title', 'N/A'),
            'DueDate': due_date,
            'BidSubmissionType': extracted.get('BidSubmissionType', 'N/A'),
            'TermOfBid': extracted.get('DeliveryInfo', 'N/A'),
            'PreBidMeeting': prebid_meeting,
            'Installation': 'N/A',  
            'BidBondRequirement': 'Yes' if any('bid bond' in str(term).lower() for term in extracted.get('KeyTerms', [])) else 'N/A',
            'DeliveryDate': extracted.get('DeliveryInfo', 'N/A'),
            'PaymentTerms': 'N/A',  
            'AdditionalDocumentationRequired': 'N/A',  
            'MFGforRegistration': 'N/A',  
            'ContractorCooperativeToUse': 'N/A',  
            'Model_no': 'N/A',  
            'Part_no': 'N/A',  
            'Product': extracted.get('Description', extracted.get('Product', 'N/A')),
            'ContactInfo': extracted.get('ContactInfo', []),
            'CompanyName': extracted.get('Organization', 'N/A'),
            'BidSummary': {
                'Location': extracted.get('Location', 'N/A'),
                'PublicationDate': publication_date,
                'QuestionsDueBy': questions_due,
                'ExternalURL': extracted.get('ExternalURL', 'N/A'),
                'KeyTerms': extracted.get('KeyTerms', []),
                'Emails': extracted.get('Emails', []),
                'PhoneNumbers': extracted.get('PhoneNumbers', []),
                'MonetaryAmounts': extracted.get('MonetaryAmounts', []),
                'Requirements': extracted.get('Requirements', []),
                'ContactNames': extracted.get('ContactNames', [])
            },
            'ProductSpecification': extracted.get('Description', extracted.get('Product', 'N/A'))
        }
        
        return structured_output
    
    def save_to_json(self, data: Dict[str, Any], output_file: str):
        """Save extracted data to JSON file with proper formatting"""
        try:
            with open(output_file, 'w', encoding='utf-8') as file:
                json.dump(data, file, indent=2, ensure_ascii=False)
            print(f"Data saved to {output_file}")
        except Exception as e:
            print(f"Error saving to JSON: {str(e)}")
    
    def run_complete_solution(self):
        """Run the complete solution for all RFP documents"""
        print("Starting RFP Document Extractor")

        
        # Process Bid1 folder
        print("\nProcessing Bid1 folder...")
        bid1_data = self.process_bid_folder("Campus hiring-2026 assignment/Bid1", "Bid1")
        bid1_structured = self.generate_final_structured_output(bid1_data)
        self.save_to_json(bid1_structured, "final_bid1_structured_data.json")
        
        # Process Bid2 folder
        print("\nProcessing Bid2 folder...")
        bid2_data = self.process_bid_folder("Campus hiring-2026 assignment/Bid2", "Bid2")
        bid2_structured = self.generate_final_structured_output(bid2_data)
        self.save_to_json(bid2_structured, "final_bid2_structured_data.json")
        
        # Combine everything into one big file
        combined_data = {
            'Bid1': bid1_structured,
            'Bid2': bid2_structured,
            'ProcessingInfo': {
                'TotalDocumentsProcessed': bid1_data['ProcessingStats']['TotalDocuments'] + bid2_data['ProcessingStats']['TotalDocuments'],
                'HTMLDocuments': bid1_data['ProcessingStats']['HTMLDocuments'] + bid2_data['ProcessingStats']['HTMLDocuments'],
                'PDFDocuments': bid1_data['ProcessingStats']['PDFDocuments'] + bid2_data['ProcessingStats']['PDFDocuments'],
                'SuccessfulExtractions': bid1_data['ProcessingStats']['SuccessfulExtractions'] + bid2_data['ProcessingStats']['SuccessfulExtractions'],
                'ProcessingDate': datetime.now().isoformat(),
                'SolutionVersion': 'Complete v1.0'
            }
        }
        
        self.save_to_json(combined_data, "final_all_bids_structured_data.json")
        
        # Print summary
        print("Done!")
        print("\nSummary:")
        print(f"   - Total Documents: {combined_data['ProcessingInfo']['TotalDocumentsProcessed']}")
        print(f"   - HTML Documents: {combined_data['ProcessingInfo']['HTMLDocuments']}")
        print(f"   - PDF Documents: {combined_data['ProcessingInfo']['PDFDocuments']}")
        # print(f"   - Successful Extractions: {combined_data['ProcessingInfo']['SuccessfulExtractions']}")
        
        print("\nGenerated Files:")
        print("   - final_bid1_structured_data.json")
        print("   - final_bid2_structured_data.json")
        print("   - final_all_bids_structured_data.json")

def main():
    """Run the extractor"""
    solution = RFPExtractor()
    solution.run_complete_solution()

if __name__ == "__main__":
    main()
