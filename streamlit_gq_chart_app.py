# streamlit_GQ_app.py - Complete Streamlit Web App aug15th 2025
"""
Streamlit web app for GQ Chart Generator
Run with: streamlit run streamlit_GQ_app.py
"""

# IMPORTANT: Force matplotlib backend via environment variable BEFORE any imports
# This is the most reliable way to ensure Agg backend on all platforms
import os
os.environ['MPLBACKEND'] = 'Agg'

import matplotlib
matplotlib.use('Agg')  # Belt and suspenders

# Force consistent DPI and font scaling across all environments
matplotlib.rcParams['figure.dpi'] = 150
matplotlib.rcParams['savefig.dpi'] = 150

# Windows renders fonts smaller than Linux - apply scale factor
import sys
FONT_SCALE = 1.4 if sys.platform == 'win32' else 1.0

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.lines import Line2D
import numpy as np
import os
import re
import tempfile
import zipfile
from io import BytesIO
import base64
from matplotlib.font_manager import FontProperties

# Page configuration
st.set_page_config(
    page_title="GQ Chart Generator",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
@font-face {
    font-family: 'Gellix';
    src: url('Gellix-Regular.ttf') format('truetype');
    font-weight: normal;
}
html, body, [class*='css'], .stApp, .stTextInput, .stButton, .stSelectbox, .stDataFrame, .stMetric, .stMarkdown, .stHeader, .stSubheader, .stCaption, .stSidebar, .stTabs, .stTab, .stAlert, .stDownloadButton, .stProgress, .stTable, .stRadio, .stCheckbox, .stSlider, .stNumberInput, .stFileUploader, .stForm, .stFormSubmitButton, .stTextArea, .stText, .stTitle, .stContainer, .stColumn, .stExpander, .stTooltip, .stException, .stError, .stWarning, .stSuccess, .stInfo, .stCode, .stJson, .stVegaLiteChart, .stPlotlyChart, .stAltairChart, .stBokehChart, .stPydeckChart, .stGraphvizChart, .stDeckGlChart, .stArrowVegaLiteChart, .stArrowPlotlyChart, .stArrowAltairChart, .stArrowBokehChart, .stArrowPydeckChart, .stArrowGraphvizChart, .stArrowDeckGlChart {
    font-family: 'Gellix', Arial, sans-serif !important;
}
/* Ensure all markdown content uses Gellix */
.stMarkdown, .stMarkdown p, .stMarkdown ul, .stMarkdown ol, .stMarkdown li, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3, .stMarkdown h4, .stMarkdown h5, .stMarkdown h6, .stMarkdown strong, .stMarkdown em, .stMarkdown code, .stMarkdown pre {
    font-family: 'Gellix', Arial, sans-serif !important;
}
.main-header {
    font-size: 2.5rem;
    color: #1f77b4;
    text-align: center;
    margin-bottom: 2rem;
    font-family: 'Gellix', Arial, sans-serif !important;
}
.metric-container {
    background-color: #f0f2f6;
    padding: 1rem;
    border-radius: 0.5rem;
    margin: 0.5rem 0;
    font-family: 'Gellix', Arial, sans-serif !important;
}
.success-message {
    background-color: #d4edda;
    color: #155724;
    padding: 0.75rem;
    border-radius: 0.25rem;
    border: 1px solid #c3e6cb;
    font-family: 'Gellix', Arial, sans-serif !important;
}
</style>
""", unsafe_allow_html=True)

def sentence_case_criteria(criteria):
    """Sentence-case a criteria label, preserving acronyms."""
    # Smart case processing - preserve acronyms, sentence case for others
    words = criteria.split(' ')
    processed_words = []
    # Common acronyms to preserve
    acronyms = {'API', 'APIs', 'UI', 'UX', 'AI', 'ML', 'IT', 'CRM', 'ERP', 'ROI', 'KPI', 'SaaS', 'IoT', 'SDK', 'REST'}

    def is_mixed_case(w):
        # A capital after the first letter of a letter run marks a deliberate spelling (GraphRAG, NoSQL)
        return any(any(c.isupper() for c in r[1:]) and not r.isupper() for r in re.findall(r'[A-Za-z]+', w))

    for i, word in enumerate(words):
        # Check if word contains hyphens (e.g., "AI-First")
        if '-' in word:
            # Process each part of hyphenated word separately
            parts = word.split('-')
            processed_parts = []
            for j, part in enumerate(parts):
                if part.isupper() or (len(part) <= 3 and part.isalpha()) or part in acronyms or is_mixed_case(part):
                    processed_parts.append(part)  # Keep acronyms as-is
                else:
                    # Apply lowercase to non-acronyms in hyphenated words
                    processed_parts.append(part.lower())
            processed_words.append('-'.join(processed_parts))
        # Check if word is likely an acronym (all caps, 2-3 letters, or in our acronym list)
        elif word.isupper() or (len(word) <= 3 and word.isalpha()) or word in acronyms or is_mixed_case(word):
            processed_words.append(word)  # Keep acronyms as-is
        else:
            # Apply sentence case to non-acronyms (first letter only if it's the first word)
            if i == 0:
                processed_words.append(word[0].upper() + word[1:].lower())
            else:
                processed_words.append(word.lower())
    label = ' '.join(processed_words)
    # The label always starts with a capital, even when its first word is hyphenated or short
    return label[0].upper() + label[1:]


class StreamlitGQGenerator:
    def __init__(self):
        self.data = None
        self.MAX_CRITERIA_DISPLAY = 5
        self.non_participation_vendors = set()  # Track vendors with Non-Participation flag
        
        # Professional color palette - exact match to target
        self.colors = {
            'capabilities': '#4285F4',    # Clean blue
            'momentum': '#54F2BF',        # Bright teal
            'field_line': '#9E9E9E',      # Medium gray for connecting lines
            'field_markers': '#757575',   # Darker gray for min/max markers
            'range_bg': '#E8E8E8',        # Light gray for range background
            'text_primary': '#212121',    # Dark gray for primary text
            'text_secondary': '#616161',  # Medium gray for secondary text
            'grid': '#E0E0E0',           # Light gray for grid
            'background': '#FFFFFF'       # Pure white background
        }
        
        # Load Gellix font for matplotlib
        try:
            self.custom_font = FontProperties(fname='Gellix-Regular.ttf')
        except Exception:
            self.custom_font = FontProperties(family='Arial', style='normal', weight='normal')
    
    def load_data(self, uploaded_file):
        """Load data from uploaded file"""
        try:
            if uploaded_file.name.lower().endswith('.csv'):
                self.data = pd.read_csv(uploaded_file)
            elif uploaded_file.name.lower().endswith(('.xlsx', '.xls')):
                # Try to read 'OutputData' sheet first, skip first 2 rows
                # Handle sheet names with trailing/leading whitespace
                try:
                    xl = pd.ExcelFile(uploaded_file)
                    output_sheet = None
                    for sheet in xl.sheet_names:
                        if sheet.strip().lower() == 'outputdata':
                            output_sheet = sheet
                            break

                    if output_sheet:
                        self.data = pd.read_excel(uploaded_file, sheet_name=output_sheet, skiprows=2)
                    else:
                        # If 'OutputData' sheet doesn't exist, read first sheet
                        self.data = pd.read_excel(uploaded_file)
                except ValueError:
                    # If reading fails, try first sheet
                    self.data = pd.read_excel(uploaded_file)
            else:
                raise ValueError("Unsupported file type. Please upload CSV or Excel file.")

            # Convert all column names to strings to handle Excel formatting issues
            self.data.columns = [str(col) for col in self.data.columns]

            # Step 1: Try to find standard format (case/space agnostic)
            required_columns = ['vendor', 'sum', 'criteria', 'axis', 'year']
            col_map = {}
            for req in required_columns:
                for col in self.data.columns:
                    if col.strip().lower() == req:
                        col_map[req] = col
                        break
            columns_set = set([c.strip().lower() for c in self.data.columns])
            missing_columns = [col for col in required_columns if col not in columns_set]

            if not missing_columns:
                # Standard format: normalize key columns only
                self.data.rename(columns={col_map[k]: k for k in col_map}, inplace=True)
                self.data['sum'] = pd.to_numeric(self.data['sum'], errors='coerce').fillna(0)
                # Strip whitespace from string columns
                for col in ['vendor', 'criteria', 'axis']:
                    self.data[col] = self.data[col].astype(str).str.strip()
                # Optional 'label' column: exact chart text for a criterion
                for col in self.data.columns:
                    if col.strip().lower() == 'label':
                        self.data.rename(columns={col: 'label'}, inplace=True)
                        self.data['label'] = self.data['label'].fillna('').astype(str).str.strip()
                        break
                # Extract non-participation vendors
                self._extract_non_participation_vendors(uploaded_file)
                return True, "Data loaded successfully!"
            else:
                # Step 2: Try wide format (case/space agnostic for id_vars)
                required_id_vars = ['criteria', 'axis', 'year']
                id_var_map = {}
                for req in required_id_vars:
                    for col in self.data.columns:
                        if col.strip().lower() == req:
                            id_var_map[req] = col
                            break
                    else:
                        raise ValueError(f"Required column '{req}' not found in file columns: {self.data.columns.tolist()}")
                id_vars = [id_var_map[req] for req in required_id_vars]
                # Optional 'label' column is an id column, not a vendor
                for col in self.data.columns:
                    if col.strip().lower() == 'label':
                        id_var_map['label'] = col
                        id_vars.append(col)
                        break
                vendor_columns = [col for col in self.data.columns if col not in id_vars]
                if vendor_columns:
                    # Filter out vendor columns that would result in '0' or 'Unnamed:' values
                    filtered_vendor_columns = []
                    for col in vendor_columns:
                        # Check if this column would result in problematic vendor names
                        if col != '0' and not col.startswith('Unnamed:'):
                            filtered_vendor_columns.append(col)
                    
                    if not filtered_vendor_columns:
                        raise ValueError(f"No valid vendor columns found after filtering. Original vendor columns: {vendor_columns}")
                    
                    melted = pd.melt(self.data, id_vars=id_vars, value_vars=filtered_vendor_columns,
                                     var_name='vendor', value_name='sum')
                    # Rename id_vars to expected names
                    melted.rename(columns={id_var_map['criteria']: 'criteria',
                                           id_var_map['axis']: 'axis',
                                           id_var_map['year']: 'year'}, inplace=True)
                    if 'label' in id_var_map:
                        melted.rename(columns={id_var_map['label']: 'label'}, inplace=True)
                        melted['label'] = melted['label'].fillna('').astype(str).str.strip()
                    # Filter out rows where vendor is '0' or 'Unnamed:' (phantom rows from Excel)
                    melted = melted[(melted['vendor'] != '0') & (~melted['vendor'].str.startswith('Unnamed:', na=False))]
                    self.data = melted
                    self.data['sum'] = pd.to_numeric(self.data['sum'], errors='coerce').fillna(0)
                    # Strip whitespace from string columns
                    for col in ['vendor', 'criteria', 'axis']:
                        self.data[col] = self.data[col].astype(str).str.strip()
                    # Ensure all required columns are present
                    columns_set = set(self.data.columns)
                    for col in ['vendor', 'sum', 'criteria', 'axis', 'year']:
                        if col not in columns_set:
                            raise ValueError(f"Column '{col}' missing after melting. Columns found: {self.data.columns.tolist()}")
                    # Extract non-participation vendors
                    self._extract_non_participation_vendors(uploaded_file)
                    return True, "Wide-format data loaded and transformed successfully!"
                else:
                    raise ValueError(f"No vendor columns found in wide-format data. Columns found: {self.data.columns.tolist()}")

        except Exception as e:
            return False, f"Error loading file: {str(e)}"

    def _extract_non_participation_vendors(self, uploaded_file=None):
        """Extract vendors with Non-Participation Vendor Flag = 1 from row 2 of Excel"""
        self.non_participation_vendors = set()

        if uploaded_file is None:
            return

        try:
            # Reset file pointer
            uploaded_file.seek(0)
            # Read first 3 rows without skipping to get the flag row and header row
            raw_df = pd.read_excel(uploaded_file, sheet_name='OutputData', nrows=3, header=None)

            # Row 1 (index 1) contains the Non-Participation Vendor Flag values
            # Row 2 (index 2) contains the vendor names as headers
            flag_row = raw_df.iloc[1]
            header_row = raw_df.iloc[2]

            # Find vendors where the flag is 1
            for col_idx in range(len(header_row)):
                vendor_name = header_row.iloc[col_idx]
                flag_value = flag_row.iloc[col_idx]

                # Check if this is a vendor column (not Year, Axis, Criteria, Average, etc.)
                if pd.notna(vendor_name) and isinstance(vendor_name, str):
                    vendor_name = vendor_name.strip()
                    # Skip non-vendor columns
                    if vendor_name.lower() in ['year', 'axis', 'criteria', 'label', 'average', 'nan', '']:
                        continue
                    # Check if flag is 1
                    try:
                        if pd.to_numeric(flag_value, errors='coerce') == 1:
                            self.non_participation_vendors.add(vendor_name)
                    except:
                        pass

            # Reset file pointer for any subsequent reads
            uploaded_file.seek(0)
        except Exception:
            # If extraction fails, continue without flags
            pass

    def get_vendors(self):
        """Get list of available vendors"""
        if self.data is not None:
            return sorted(self.data['vendor'].unique())
        return []
    
    def get_years(self):
        """Get list of available years"""
        if self.data is not None:
            return sorted(self.data['year'].unique())
        return []
    
    def get_actual_combinations(self):
        """Get only the vendor/year combinations that actually exist in the data"""
        if self.data is None:
            return []
        
        combinations = []
        grouped = self.data.groupby(['vendor', 'year'])
        
        for (vendor, year), group in grouped:
            # Check if this combination has meaningful data (case-insensitive, handle NA)
            caps_data = group[group['axis'].fillna('').str.lower().isin(['capabilities', 'capability'])]
            momentum_data = group[group['axis'].fillna('').str.lower() == 'momentum']
            
            if len(caps_data) > 0 or len(momentum_data) > 0:
                combinations.append({
                    'vendor': vendor,
                    'year': year,
                    'total_records': len(group),
                    'capabilities_count': len(caps_data),
                    'momentum_count': len(momentum_data)
                })
        
        combinations.sort(key=lambda x: (x['vendor'], x['year']))
        return combinations
    
    def _criteria_label(self, criteria_data):
        """Return the file's chart label for a criterion, or '' when none is set"""
        if 'label' not in criteria_data.columns:
            return ''
        labels = [l for l in criteria_data['label'] if l]
        return labels[0] if labels else ''

    def process_axis_data(self, data, axis_types, selected_vendor, swap_out=None, swap_in=None):
        """Process data for capabilities or momentum, with optional swap for tie-breaking"""
        # Case-insensitive axis matching, handle NA values
        axis_types_lower = [a.lower() for a in axis_types]
        axis_data = data[data['axis'].fillna('').str.lower().isin(axis_types_lower)]
        criteria_stats = []
        
        for criteria in axis_data['criteria'].unique():
            criteria_data = axis_data[axis_data['criteria'] == criteria]
            vendor_rows = criteria_data[criteria_data['vendor'] == selected_vendor]
            vendor_score = vendor_rows['sum'].iloc[0] if len(vendor_rows) > 0 else 0
            all_scores = criteria_data['sum'].tolist()
            
            if all_scores:
                criteria_stats.append({
                    'criteria': criteria,
                    'label': self._criteria_label(criteria_data),
                    'vendor_score': vendor_score,
                    'min_score': min(all_scores),
                    'max_score': max(all_scores),
                    'axis': axis_types[0]
                })
        
        criteria_stats.sort(key=lambda x: x['vendor_score'], reverse=True)

        # Handle swap if specified (for tie-breaking)
        if swap_out and swap_in:
            # Find indices
            swap_out_idx = None
            swap_in_idx = None
            for i, item in enumerate(criteria_stats):
                if item['criteria'] == swap_out:
                    swap_out_idx = i
                if item['criteria'] == swap_in:
                    swap_in_idx = i

            # Only swap if both found and swap_out is in top N and swap_in is outside
            if (swap_out_idx is not None and swap_in_idx is not None and
                swap_out_idx < self.MAX_CRITERIA_DISPLAY and
                swap_in_idx >= self.MAX_CRITERIA_DISPLAY):
                # Swap positions
                criteria_stats[swap_out_idx], criteria_stats[swap_in_idx] = \
                    criteria_stats[swap_in_idx], criteria_stats[swap_out_idx]

        return criteria_stats[:self.MAX_CRITERIA_DISPLAY]

    def get_all_criteria_sorted(self, data, axis_types, selected_vendor):
        """Get all criteria sorted by vendor_score descending (no limit)."""
        axis_types_lower = [a.lower() for a in axis_types]
        axis_data = data[data['axis'].fillna('').str.lower().isin(axis_types_lower)]
        criteria_stats = []

        for criteria in axis_data['criteria'].unique():
            criteria_data = axis_data[axis_data['criteria'] == criteria]
            vendor_rows = criteria_data[criteria_data['vendor'] == selected_vendor]
            vendor_score = vendor_rows['sum'].iloc[0] if len(vendor_rows) > 0 else 0
            all_scores = criteria_data['sum'].tolist()

            if all_scores:
                criteria_stats.append({
                    'criteria': criteria,
                    'label': self._criteria_label(criteria_data),
                    'vendor_score': vendor_score,
                    'min_score': min(all_scores),
                    'max_score': max(all_scores),
                    'axis': axis_types[0]
                })

        criteria_stats.sort(key=lambda x: x['vendor_score'], reverse=True)
        return criteria_stats

    def detect_ties_at_cutoff(self, all_criteria):
        """Detect ties at the MAX_CRITERIA_DISPLAY cutoff position."""
        if len(all_criteria) <= self.MAX_CRITERIA_DISPLAY:
            return False, None, [], []

        cutoff_idx = self.MAX_CRITERIA_DISPLAY - 1  # index 4 for top 5
        cutoff_score = all_criteria[cutoff_idx]['vendor_score']
        next_score = all_criteria[cutoff_idx + 1]['vendor_score']

        if cutoff_score != next_score:
            return False, None, [], []

        # Find all criteria with the cutoff score
        included_tied = [c['criteria'] for c in all_criteria[:self.MAX_CRITERIA_DISPLAY]
                         if c['vendor_score'] == cutoff_score]
        excluded_tied = [c['criteria'] for c in all_criteria[self.MAX_CRITERIA_DISPLAY:]
                         if c['vendor_score'] == cutoff_score]

        return True, cutoff_score, included_tied, excluded_tied

    def create_chart(self, vendor, year, cap_swap=None, mom_swap=None):
        """Create chart and return matplotlib figure"""
        if self.data is None:
            raise ValueError("No data loaded")
        
        year_data = self.data[self.data['year'] == year]
        if len(year_data) == 0:
            raise ValueError(f"No data found for year {year}")
        
        if vendor not in year_data['vendor'].unique():
            raise ValueError(f"Vendor '{vendor}' not found in {year} data")
        
        # Extract swap parameters
        cap_swap_out, cap_swap_in = cap_swap if cap_swap else (None, None)
        mom_swap_out, mom_swap_in = mom_swap if mom_swap else (None, None)

        capabilities_data = self.process_axis_data(year_data, ['Capabilities', 'Capability'], vendor,
                                                   swap_out=cap_swap_out, swap_in=cap_swap_in)
        momentum_data = self.process_axis_data(year_data, ['Momentum'], vendor,
                                               swap_out=mom_swap_out, swap_in=mom_swap_in)
        
        if not capabilities_data and not momentum_data:
            raise ValueError(f"No capabilities or momentum data found for {vendor} in {year}")
        
        # Create matplotlib figure
        plt.rcParams.update({
            'font.size': 14,
            'font.weight': 'bold',
            'axes.linewidth': 0.8,
            'axes.spines.left': True,
            'axes.spines.bottom': True,
            'axes.spines.top': False,
            'axes.spines.right': False,
            'xtick.bottom': True,
            'xtick.top': False,
            'ytick.left': False,
            'ytick.right': False,
            'axes.grid': False,
            'grid.alpha': 0.3,
            'figure.facecolor': 'white',
            'axes.facecolor': 'white'
        })
        
        fig = plt.figure(figsize=(16, 8), dpi=150, facecolor='white')
        
        # Title and layout
        title_height = 0.12
        legend_height = 0.08
        margin_top = 0.05
        margin_bottom = 0.14
        chart_height = 1 - title_height - legend_height - margin_top - margin_bottom
        
        # Main title
    
        
        # Chart areas
        left_margin = 0.06
        right_margin = 0.06
        center_gap = 0.12
        chart_width = (1 - left_margin - right_margin - center_gap) / 2
        chart_bottom = margin_bottom
        
        # Create subplots
        ax1 = fig.add_axes([left_margin, chart_bottom, chart_width, chart_height])
        ax2 = fig.add_axes([left_margin + chart_width + center_gap + 0.02, chart_bottom, chart_width, chart_height])
        
        # Create charts
        if capabilities_data:
            self._create_GQ(ax1, capabilities_data, 'Top capabilities', self.colors['capabilities'])
        else:
            self._create_empty_chart(ax1, 'Top capabilities')
            
        if momentum_data:
            self._create_GQ(ax2, momentum_data, 'Top momentum', self.colors['momentum'])
        else:
            self._create_empty_chart(ax2, 'Top momentum')
        
        # Create legend
        self._create_legend(fig)
        
        # Add explanatory text below the charts
        fig.text(0.5, 0.04, 'Charts show top scoring criteria for each vendor',
                fontsize=int(14 * FONT_SCALE), ha='center', va='bottom',
                color=self.colors['text_secondary'], style='italic', fontproperties=self.custom_font, weight='bold')

        # Add non-participation note on separate line if applicable
        if vendor in self.non_participation_vendors:
            fig.text(0.5, 0.01, 'Note: Vendor did not participate in the GQ',
                    fontsize=13, ha='center', va='bottom',
                    color=self.colors['text_secondary'], style='italic', fontproperties=self.custom_font, weight='bold')
        
        plt.tight_layout()
        return fig
    
    def _create_GQ(self, ax, data, chart_type, dot_color):
        """Create GQ chart on axis"""
        if not data:
            return
        
        data = list(reversed(data))
        n_items = len(data)
        y_positions = np.arange(n_items)
        
        ax.set_xlim(0, 3.2)
        ax.set_ylim(-0.5, n_items - 0.5)
        
        # Draw elements
        for i, item in enumerate(data):
            y_pos = y_positions[i]
            
            # Background range bar shows field min/max
            range_width = item['max_score'] - item['min_score']
            if range_width > 0:
                range_rect = patches.Rectangle(
                    (item['min_score'], y_pos - 0.12), range_width, 0.24,
                    facecolor=self.colors['range_bg'], edgecolor='none', zorder=1
                )
                ax.add_patch(range_rect)

            # Vendor score (plot all scores including 0)
            ax.scatter([item['vendor_score']], [y_pos], s=200, c=dot_color,
                      edgecolors=dot_color, linewidths=1.5, alpha=1, zorder=4)
        
        # Configure axes
        ax.set_xticks([0, 1, 2, 3])
        ax.set_xticklabels(['0', '1', '2', '3'], fontsize=15,
                          color=self.colors['text_secondary'], fontproperties=self.custom_font, weight='bold')
        ax.set_xlabel('Criteria-level score', fontsize=12,
                     color=self.colors['text_primary'], labelpad=8, fontproperties=self.custom_font, weight='bold')
        
        # Y-axis labels
        y_labels = []
        for item in data:
            label = item.get('label', '')
            if label:
                # A label from the file is shown exactly as written
                criteria = label
            else:
                criteria = item['criteria'].strip()
                if criteria:
                    criteria = sentence_case_criteria(criteria)
                criteria = criteria.replace(' and ', ' & ')
            if len(criteria) > 20:
                words = criteria.split(' ')
                lines = []
                current_line = ''
                for word in words:
                    test_line = current_line + (' ' + word if current_line else word)
                    if len(test_line) <= 20:
                        current_line = test_line
                    else:
                        if current_line:
                            lines.append(current_line)
                        current_line = word
                if current_line:
                    lines.append(current_line)
                y_labels.append('\n'.join(lines))
            else:
                y_labels.append(criteria)
        
        ax.set_yticks(y_positions)
        ax.set_yticklabels(y_labels, fontsize=17, ha='right',
                          color=self.colors['text_primary'], fontproperties=self.custom_font, weight='bold')
        ax.set_title(chart_type, fontsize=18, fontweight='bold',
                    color=self.colors['text_primary'],
                    pad=15,
                    fontproperties=self.custom_font)
        
        # Style spines
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['bottom'].set_color(self.colors['text_secondary'])
        ax.spines['bottom'].set_linewidth(0.8)
        ax.spines['left'].set_color(self.colors['text_secondary'])
        ax.spines['left'].set_linewidth(0.8)
        ax.tick_params(left=False, bottom=True, length=3, width=0.5, 
                      color=self.colors['text_secondary'])
    
    def _create_empty_chart(self, ax, chart_type):
        """Create empty chart placeholder"""
        ax.text(0.5, 0.5, f'No {chart_type} data available',
               transform=ax.transAxes, ha='center', va='center',
               fontsize=17, color=self.colors['text_secondary'],
               style='italic', fontproperties=self.custom_font, weight='bold')
        ax.set_xlim(0, 3)
        ax.set_ylim(0, 1)
        ax.set_title(chart_type, fontsize=18, fontweight='bold',
                    color=self.colors['text_primary'], pad=15, fontproperties=self.custom_font)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_xticks([])
        ax.set_yticks([])
    
    def _create_legend(self, fig):
        """Create legend"""
        legend_elements = [
            patches.Patch(facecolor=self.colors['range_bg'], edgecolor='none', label='Field range'),
            Line2D([0], [0], marker='o', color='w', label='Capabilities',
                   markerfacecolor=self.colors['capabilities'], markersize=12, lw=0),
            Line2D([0], [0], marker='o', color='w', label='Momentum',
                   markerfacecolor=self.colors['momentum'], markersize=12, lw=0),
        ]

        leg = fig.legend(handles=legend_elements, loc='upper center', bbox_to_anchor=(0.5, 0.87),
                  ncol=3, frameon=False, fontsize=18)
        for text in leg.get_texts():
            text.set_fontproperties(self.custom_font)
            text.set_weight('bold')

# Initialize session state
if 'generator' not in st.session_state:
    st.session_state.generator = StreamlitGQGenerator()
if 'data_loaded' not in st.session_state:
    st.session_state.data_loaded = False
if 'cap_swap' not in st.session_state:
    st.session_state.cap_swap = {}  # {(vendor, year): (swap_out, swap_in)}
if 'mom_swap' not in st.session_state:
    st.session_state.mom_swap = {}

# Main App
def main():
    # Header
    st.markdown('<h1 class="main-header">GQ Chart Generator</h1>', unsafe_allow_html=True)
   
    
    # Sidebar for file upload and data info
    with st.sidebar:
        st.header("Data Input")
        
        uploaded_file = st.file_uploader(
            "Upload your data file",
            type=['csv', 'xlsx', 'xls'],
            help="Upload Excel or CSV file with columns: vendor, sum, criteria, axis, year"
        )
        
        if uploaded_file is not None:
            if st.button("Load Data", type="primary"):
                with st.spinner("Loading data..."):
                    success, message = st.session_state.generator.load_data(uploaded_file)
                    if success:
                        st.success(message)
                        st.session_state.data_loaded = True
                        
                        # Show data summary
                        data = st.session_state.generator.data
                        actual_combinations = st.session_state.generator.get_actual_combinations()
                        
                        st.markdown("### Data Summary")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.metric("Total Records", len(data))
                            st.metric("Vendors", len(st.session_state.generator.get_vendors()))
                        with col2:
                            st.metric("Years", len(st.session_state.generator.get_years()))
                            st.metric("Valid Combinations", len(actual_combinations))
                            
                    else:
                        st.error(message)
                        st.session_state.data_loaded = False
        
        # Show sample data format
        if not st.session_state.data_loaded:
            st.markdown("### Required Data Formats")
            st.markdown("This app now supports two input formats:")
            st.markdown("**1. Standard (long) format:** Each row is a vendor/criteria/axis/year/score combination.")
            sample_data_long = pd.DataFrame({
                'vendor': ['Vendor A', 'Vendor B', 'Vendor C'],
                'sum': [2.5, 2.0, 2.4],
                'criteria': ['Market share']*3,
                'axis': ['Momentum']*3,
                'year': [2025]*3
            })
            st.dataframe(sample_data_long, use_container_width=True)
            st.caption("Your file should have these exact column names for standard format.")

            st.markdown("**2. Wide format:** Each vendor is a column, with scores as values. Columns must include 'criteria', 'axis', 'year', and one or more vendor columns.")
            sample_data_wide = pd.DataFrame({
                'criteria': ['Market share', 'Market share'],
                'axis': ['Momentum', 'Momentum'],
                'year': [2025, 2026],
                'Vendor A': [2.5, 2.6],
                'Vendor B': [2.0, 2.1],
                'Vendor C': [2.4, 2.5]
            })
            st.dataframe(sample_data_wide, use_container_width=True)
            st.caption("Wide format: 'criteria', 'axis', 'year' columns plus one or more vendor columns. The app will automatically convert this format.")
            st.caption("Optional: a 'Label' column sets the exact chart text for a criterion, shown as written. Leave it blank to use the criteria name.")
    
    # Main content area
    if st.session_state.data_loaded:
        data = st.session_state.generator.data
        vendors = st.session_state.generator.get_vendors()
        years = st.session_state.generator.get_years()
        actual_combinations = st.session_state.generator.get_actual_combinations()
        
        # Chart generation options
        st.markdown("## Chart Options")
        
        tab1, tab2, tab3 = st.tabs(["Single Chart", "Batch Creation", "Data Preview"])
        
        with tab1:
            col1, col2 = st.columns(2)
            
            with col1:
                selected_vendor = st.selectbox("Select Vendor", vendors, key="single_vendor")
            with col2:
                selected_year = st.selectbox("Select Year", years, key="single_year")

            # Tie detection and swap UI
            year_data = data[data['year'] == selected_year]
            cap_swap = None
            mom_swap = None

            if selected_vendor in year_data['vendor'].unique():
                # Check for ties in Capabilities
                all_cap = st.session_state.generator.get_all_criteria_sorted(
                    year_data, ['Capabilities', 'Capability'], selected_vendor)
                cap_has_ties, cap_score, cap_included, cap_excluded = \
                    st.session_state.generator.detect_ties_at_cutoff(all_cap)

                if cap_has_ties and cap_excluded:
                    st.markdown(f"**Capabilities:** Tied criteria at cutoff (score: {cap_score})")
                    col_a, col_b = st.columns(2)
                    with col_a:
                        cap_swap_out = st.selectbox(
                            "Currently showing:",
                            options=cap_included,
                            key="cap_swap_out"
                        )
                    with col_b:
                        cap_swap_in = st.selectbox(
                            "Swap with:",
                            options=["(no swap)"] + cap_excluded,
                            key="cap_swap_in"
                        )
                    if cap_swap_in != "(no swap)":
                        cap_swap = (cap_swap_out, cap_swap_in)

                # Check for ties in Momentum
                all_mom = st.session_state.generator.get_all_criteria_sorted(
                    year_data, ['Momentum'], selected_vendor)
                mom_has_ties, mom_score, mom_included, mom_excluded = \
                    st.session_state.generator.detect_ties_at_cutoff(all_mom)

                if mom_has_ties and mom_excluded:
                    st.markdown(f"**Momentum:** Tied criteria at cutoff (score: {mom_score})")
                    col_c, col_d = st.columns(2)
                    with col_c:
                        mom_swap_out = st.selectbox(
                            "Currently showing:",
                            options=mom_included,
                            key="mom_swap_out"
                        )
                    with col_d:
                        mom_swap_in = st.selectbox(
                            "Swap with:",
                            options=["(no swap)"] + mom_excluded,
                            key="mom_swap_in"
                        )
                    if mom_swap_in != "(no swap)":
                        mom_swap = (mom_swap_out, mom_swap_in)

            if st.button("Generate Single Chart", type="primary"):
                try:
                    with st.spinner(f"Creating chart for {selected_vendor} ({selected_year})..."):
                        fig = st.session_state.generator.create_chart(
                            selected_vendor, selected_year,
                            cap_swap=cap_swap, mom_swap=mom_swap)
                        
                        # Display chart
                        st.pyplot(fig)
                        
                        # Download options
                        st.markdown("### Download Chart")
                        
                        col1, col2, col3 = st.columns(3)
                        
                        with col1:
                            # PNG download
                            img_buffer = BytesIO()
                            fig.savefig(img_buffer, format='png', bbox_inches='tight', 
                                       facecolor='white', dpi=150)
                            img_buffer.seek(0)
                            
                            st.download_button(
                                label="Download PNG",
                                data=img_buffer.getvalue(),
                                file_name=f"{selected_vendor}_{selected_year}_chart.png",
                                mime="image/png"
                            )
                        
                        with col2:
                            # SVG download
                            svg_buffer = BytesIO()
                            fig.savefig(svg_buffer, format='svg', bbox_inches='tight', facecolor='white')
                            svg_buffer.seek(0)
                            
                            st.download_button(
                                label="Download SVG",
                                data=svg_buffer.getvalue(),
                                file_name=f"{selected_vendor}_{selected_year}_chart.svg",
                                mime="image/svg+xml"
                            )
                        
                        with col3:
                            # PDF download
                            pdf_buffer = BytesIO()
                            fig.savefig(pdf_buffer, format='pdf', bbox_inches='tight', facecolor='white')
                            pdf_buffer.seek(0)
                            
                            st.download_button(
                                label="Download PDF",
                                data=pdf_buffer.getvalue(),
                                file_name=f"{selected_vendor}_{selected_year}_chart.pdf",
                                mime="application/pdf"
                            )
                        
                        plt.close(fig)
                        
                        st.markdown("""
                        <div class="success-message">
                        <strong>Chart created successfully!</strong><br>
                        PNG: High-resolution preview<br>
                        SVG: Vector format for Adobe InDesign<br>
                        PDF: Print-ready format
                        </div>
                        """, unsafe_allow_html=True)
                        
                except Exception as e:
                    st.error(f"Error creating chart: {str(e)}")
        
        with tab2:
            st.markdown("### Batch Chart Creation")
            
            # Show batch preview
            all_possible = len(vendors) * len(years)
            st.info(f"Smart Batch Processing: Will create {len(actual_combinations)} charts from actual data combinations (not {all_possible} possible combinations)")
            
            # Preview table
            if actual_combinations:
                preview_df = pd.DataFrame(actual_combinations)
                st.markdown("Combinations to be processed:")
                st.dataframe(
                    preview_df[['vendor', 'year', 'total_records', 'capabilities_count', 'momentum_count']], 
                    use_container_width=True
                )
            
            if st.button("Create All Charts", type="primary"):
                if not actual_combinations:
                    st.warning("No valid vendor/year combinations found in your data.")
                else:
                    progress_bar = st.progress(0)
                    status_text = st.empty()
                    
                    try:
                        # Create zip file for all charts
                        zip_buffer = BytesIO()
                        with zipfile.ZipFile(zip_buffer, 'w') as zip_file:
                            for i, combo in enumerate(actual_combinations):
                                vendor = combo['vendor']
                                year = combo['year']
                                
                                progress = (i + 1) / len(actual_combinations)
                                progress_bar.progress(progress)
                                status_text.text(f"Creating chart {i+1}/{len(actual_combinations)}: {vendor} ({year})")
                                
                                try:
                                    fig = st.session_state.generator.create_chart(vendor, year)
                                    
                                    # Clean vendor name for filename
                                    clean_vendor = "".join(c for c in vendor if c.isalnum() or c in (' ', '-', '_')).rstrip()
                                    clean_vendor = clean_vendor.replace(' ', '_')
                                    
                                    # Save PNG to zip
                                    png_buffer = BytesIO()
                                    fig.savefig(png_buffer, format='png', bbox_inches='tight', 
                                               facecolor='white', dpi=150)
                                    zip_file.writestr(f"png/{clean_vendor}_{year}_chart.png", png_buffer.getvalue())
                                    
                                    # Save SVG to zip
                                    svg_buffer = BytesIO()
                                    fig.savefig(svg_buffer, format='svg', bbox_inches='tight', facecolor='white')
                                    zip_file.writestr(f"svg/{clean_vendor}_{year}_chart.svg", svg_buffer.getvalue())
                                    
                                    # Save PDF to zip
                                    pdf_buffer = BytesIO()
                                    fig.savefig(pdf_buffer, format='pdf', bbox_inches='tight', facecolor='white')
                                    zip_file.writestr(f"pdf/{clean_vendor}_{year}_chart.pdf", pdf_buffer.getvalue())
                                    
                                    plt.close(fig)
                                    
                                except Exception as e:
                                    st.warning(f"Failed to create chart for {vendor} ({year}): {str(e)}")
                        
                        status_text.text("All charts created successfully!")
                        progress_bar.progress(1.0)
                        
                        # Download zip file
                        st.download_button(
                            label="Download All Charts (ZIP)",
                            data=zip_buffer.getvalue(),
                            file_name="all_GQ_charts.zip",
                            mime="application/zip"
                        )
                        
                        st.success(f"Successfully created {len(actual_combinations)} charts! Each chart includes PNG, SVG, and PDF formats.")
                        
                    except Exception as e:
                        st.error(f"Error generating charts: {str(e)}")
        
        with tab3:
            st.markdown("### Data Preview")
            
            # Show full data
            st.dataframe(data, use_container_width=True)
            
            # Data analysis
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("Vendors by Year:")
                vendor_year_counts = data.groupby(['vendor', 'year']).size().reset_index(name='count')
                st.dataframe(vendor_year_counts, use_container_width=True)
            
            with col2:
                st.markdown("Axis Distribution:")
                axis_counts = data['axis'].value_counts()
                st.bar_chart(axis_counts)

            # Guidance: Top 8 criteria per vendor
            st.markdown("### Top 8 criteria per vendor (guidance)")
            st.caption("Use this to quickly sense‑check the chart outputs. Lists show the top 8 scoring criteria for the selected vendor and year, with field min/max for context.")

            colv, coly = st.columns(2)
            with colv:
                preview_vendor = st.selectbox("Select Vendor (preview)", vendors, key="preview_vendor")
            with coly:
                preview_year = st.selectbox("Select Year (preview)", years, key="preview_year")

            try:
                preview_year_data = data[data['year'] == preview_year]
                if preview_vendor not in set(preview_year_data['vendor'].unique()):
                    st.info(f"No rows found for {preview_vendor} in {preview_year}. Select another combination.")
                    raise ValueError("No vendor/year data")
                cap_stats = st.session_state.generator.process_axis_data(preview_year_data, ['Capabilities', 'Capability'], preview_vendor)
                mom_stats = st.session_state.generator.process_axis_data(preview_year_data, ['Momentum'], preview_vendor)

                colc, colm = st.columns(2)
                with colc:
                    st.markdown(f"**Capabilities — top {len(cap_stats)}**")
                    if cap_stats:
                        cap_df = pd.DataFrame([
                            {
                                'Rank': i + 1,
                                'Criteria': item['criteria'],
                                'Vendor score': round(float(item['vendor_score']), 2),
                                'Field min': round(float(item['min_score']), 2),
                                'Field max': round(float(item['max_score']), 2)
                            }
                            for i, item in enumerate(cap_stats)
                        ])
                        st.dataframe(cap_df, use_container_width=True)
                    else:
                        st.info("No Capabilities data found for this vendor/year.")

                with colm:
                    st.markdown(f"**Momentum — top {len(mom_stats)}**")
                    if mom_stats:
                        mom_df = pd.DataFrame([
                            {
                                'Rank': i + 1,
                                'Criteria': item['criteria'],
                                'Vendor score': round(float(item['vendor_score']), 2),
                                'Field min': round(float(item['min_score']), 2),
                                'Field max': round(float(item['max_score']), 2)
                            }
                            for i, item in enumerate(mom_stats)
                        ])
                        st.dataframe(mom_df, use_container_width=True)
                    else:
                        st.info("No Momentum data found for this vendor/year.")

            except Exception as e:
                st.warning(f"Unable to compute top criteria preview: {str(e)}")

            # Optional: Quick summaries for all vendor/year combinations
            with st.expander("Quick summaries for all vendors/years"):
                for combo in actual_combinations:
                    v = combo['vendor']
                    y = combo['year']
                    combo_year_data = data[data['year'] == y]
                    cap = st.session_state.generator.process_axis_data(combo_year_data, ['Capabilities', 'Capability'], v)
                    mom = st.session_state.generator.process_axis_data(combo_year_data, ['Momentum'], v)

                    st.markdown(f"**{v} ({y})**")
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if cap:
                            st.markdown(
                                ", ".join([item['criteria'] for item in cap])
                            )
                        else:
                            st.caption("No Capabilities data")
                    with col_b:
                        if mom:
                            st.markdown(
                                ", ".join([item['criteria'] for item in mom])
                            )
                        else:
                            st.caption("No Momentum data")
    
    else:
        # Welcome screen
        st.markdown("""
        ## Welcome to GQ Chart Generator
        
        This tool creates publication-quality GQ charts for Adobe InDesign.
        
        #### Getting Started:
        1. Upload your data file (Excel or CSV) using the sidebar
        2. Load the data to validate and preview
        3. Generate charts individually or in batch
        4. Download in multiple formats (PNG, SVG, PDF)
        5. Download the data file to send to publishing team
        
        If you receive feedback from the publishing team, feel free to make changes to the input file and re-run. The tool is set up to enable these changes. 
        
        #### Tips for success with input data:
                    
        - Vendor names should be unique and consistent across all rows
        - Scores should be a value between 0 and 3, to 1 decimal place
        - criteria should be a string, in sentence case (e.g. Market share)
        - Axis should be one of 'Momentum' or 'Capabilities' 
        - Year should be in YYYY format (e.g. 2025)
        """)

if __name__ == "__main__":
    main()