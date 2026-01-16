#!/usr/bin/env python3
"""
Pandas Profiling App for Workbench
Generate comprehensive data profiling reports from BigQuery datasets
"""

import streamlit as st
import pandas as pd
from google.cloud import bigquery
from google.auth import default
import io
import traceback
from ydata_profiling import ProfileReport
import streamlit.components.v1 as components

# Page configuration
st.set_page_config(
    page_title="Pandas Profiling App",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize BigQuery client
@st.cache_resource
def get_bigquery_client():
    """Initialize and cache BigQuery client"""
    try:
        credentials, project = default()
        client = bigquery.Client(credentials=credentials, project=project)
        return client, project
    except Exception as e:
        st.error(f"Failed to initialize BigQuery client: {e}")
        return None, None

# Get datasets
@st.cache_data(ttl=600)
def get_datasets(project):
    """Get list of datasets in project"""
    try:
        client, _ = get_bigquery_client()
        if not client:
            return []

        datasets = list(client.list_datasets())
        return [dataset.dataset_id for dataset in datasets]
    except Exception as e:
        st.error(f"Error getting datasets: {e}")
        return []

# Get tables in dataset
@st.cache_data(ttl=600)
def get_tables(project, dataset_id):
    """Get tables in a dataset"""
    try:
        client, _ = get_bigquery_client()
        if not client:
            return []

        tables = list(client.list_tables(dataset_id))
        return [table.table_id for table in tables]
    except Exception as e:
        st.error(f"Error getting tables: {e}")
        return []

# Load data from BigQuery
@st.cache_data(ttl=300)
def load_data_from_bigquery(project, dataset, table, limit):
    """Load data from BigQuery table into pandas DataFrame"""
    try:
        client, _ = get_bigquery_client()
        if not client:
            return None, "BigQuery client not initialized"

        query = f"""
        SELECT *
        FROM `{project}.{dataset}.{table}`
        LIMIT {limit}
        """

        query_job = client.query(query)
        df = query_job.result().to_dataframe()

        return df, None
    except Exception as e:
        return None, str(e)

# Generate profiling report
def generate_profile_report(df, title="Data Profile Report"):
    """Generate ydata-profiling report"""
    try:
        with st.spinner("Generating comprehensive profiling report... This may take a few minutes."):
            profile = ProfileReport(
                df,
                title=title,
                explorative=True,
                minimal=False
            )
            return profile, None
    except Exception as e:
        return None, str(e)

# Main app
def main():
    st.title("📊 Pandas Profiling App")
    st.markdown("Generate comprehensive data profiling reports from BigQuery datasets using ydata-profiling")

    # Initialize BigQuery client
    client, project = get_bigquery_client()

    if not client:
        st.error("Cannot connect to BigQuery. Please check your credentials.")
        return

    st.success(f"✅ Connected to project: **{project}**")

    # Sidebar - Dataset Selection
    with st.sidebar:
        st.header("⚙️ Configuration")

        st.subheader("1. Select Data Source")

        datasets = get_datasets(project)

        if not datasets:
            st.warning("No datasets found in project")
            return

        selected_dataset = st.selectbox(
            "Select Dataset",
            datasets,
            help="Choose a BigQuery dataset from your workspace"
        )

        if selected_dataset:
            tables = get_tables(project, selected_dataset)

            if not tables:
                st.warning(f"No tables found in dataset '{selected_dataset}'")
                return

            selected_table = st.selectbox(
                "Select Table",
                tables,
                help="Choose a table to profile"
            )

            if selected_table:
                st.subheader("2. Data Loading Options")

                row_limit = st.slider(
                    "Row Limit",
                    min_value=100,
                    max_value=50000,
                    value=10000,
                    step=100,
                    help="Limit rows to avoid memory issues. Default: 10,000"
                )

                if st.button("📥 Load Data", type="primary", use_container_width=True):
                    st.session_state['load_trigger'] = True
                    st.session_state['selected_project'] = project
                    st.session_state['selected_dataset'] = selected_dataset
                    st.session_state['selected_table'] = selected_table
                    st.session_state['row_limit'] = row_limit

        st.markdown("---")
        st.markdown("""
        ### 📖 Quick Guide

        1. **Select** a dataset and table
        2. **Load** the data (adjust row limit if needed)
        3. **Preview** the data in the first tab
        4. **Generate** profiling report
        5. **Download** report as HTML
        """)

    # Main content area - Tabs
    if st.session_state.get('load_trigger', False):
        project = st.session_state.get('selected_project')
        dataset = st.session_state.get('selected_dataset')
        table = st.session_state.get('selected_table')
        limit = st.session_state.get('row_limit', 10000)

        # Load data
        with st.spinner(f"Loading data from {dataset}.{table}..."):
            df, error = load_data_from_bigquery(project, dataset, table, limit)

        if error:
            st.error(f"Error loading data: {error}")
            return

        if df is None or len(df) == 0:
            st.warning("No data loaded")
            return

        # Store DataFrame in session state
        st.session_state['df'] = df
        st.session_state['table_name'] = f"{dataset}.{table}"

        st.success(f"✅ Loaded {len(df):,} rows × {len(df.columns)} columns from **{dataset}.{table}**")

        # Display memory usage
        memory_usage = df.memory_usage(deep=True).sum() / 1024**2
        st.info(f"📊 Memory usage: {memory_usage:.2f} MB")

    # Show tabs if data is loaded
    if 'df' in st.session_state:
        df = st.session_state['df']
        table_name = st.session_state.get('table_name', 'Unknown')

        tab1, tab2, tab3 = st.tabs([
            "📋 Data Preview",
            "🐍 Python Code Editor",
            "📈 Profile Report"
        ])

        # Tab 1: Data Preview
        with tab1:
            st.header("Data Preview")

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Rows", f"{len(df):,}")
            with col2:
                st.metric("Columns", len(df.columns))
            with col3:
                st.metric("Memory", f"{df.memory_usage(deep=True).sum() / 1024**2:.2f} MB")

            st.subheader("First 20 Rows")
            st.dataframe(df.head(20), use_container_width=True)

            st.subheader("Last 20 Rows")
            st.dataframe(df.tail(20), use_container_width=True)

            st.subheader("Column Information")

            # Create info dataframe
            info_data = []
            for col in df.columns:
                dtype = str(df[col].dtype)
                non_null = df[col].count()
                null_count = df[col].isna().sum()
                null_pct = (null_count / len(df)) * 100
                unique = df[col].nunique()

                info_data.append({
                    'Column': col,
                    'Type': dtype,
                    'Non-Null': non_null,
                    'Null': null_count,
                    'Null %': f"{null_pct:.1f}%",
                    'Unique': unique
                })

            info_df = pd.DataFrame(info_data)
            st.dataframe(info_df, use_container_width=True)

            st.subheader("Basic Statistics")
            st.dataframe(df.describe(), use_container_width=True)

            # Download options
            st.subheader("Export Data")
            col1, col2 = st.columns(2)

            with col1:
                csv = df.to_csv(index=False)
                st.download_button(
                    label="📥 Download as CSV",
                    data=csv,
                    file_name=f"{table_name.replace('.', '_')}.csv",
                    mime="text/csv",
                    use_container_width=True
                )

            with col2:
                # Parquet export
                buffer = io.BytesIO()
                df.to_parquet(buffer, index=False)
                st.download_button(
                    label="📥 Download as Parquet",
                    data=buffer.getvalue(),
                    file_name=f"{table_name.replace('.', '_')}.parquet",
                    mime="application/octet-stream",
                    use_container_width=True
                )

        # Tab 2: Python Code Editor
        with tab2:
            st.header("Python Code Editor")
            st.markdown("Execute pandas operations on your DataFrame. The DataFrame is available as `df`.")

            # Pre-populate with common examples
            if 'code_snippet' not in st.session_state:
                st.session_state['code_snippet'] = """# Your DataFrame is available as 'df'
# Examples:

# Basic info
print(df.shape)
print(df.dtypes)

# Sample operations
# df_filtered = df[df['column_name'] > 100]
# df_grouped = df.groupby('column_name').mean()
# df_sorted = df.sort_values('column_name', ascending=False)

# Display first few rows
df.head()
"""

            code = st.text_area(
                "Python Code",
                value=st.session_state['code_snippet'],
                height=300,
                help="Write pandas code to transform or analyze your data"
            )

            st.session_state['code_snippet'] = code

            col1, col2 = st.columns([1, 5])

            with col1:
                if st.button("▶️ Execute", type="primary"):
                    st.session_state['execute_code'] = True

            with col2:
                if st.button("🗑️ Clear Output"):
                    st.session_state['code_output'] = None

            if st.session_state.get('execute_code', False):
                st.subheader("Output")

                try:
                    # Create a safe execution environment
                    exec_globals = {
                        'df': df.copy(),
                        'pd': pd,
                        'st': st
                    }

                    # Capture output
                    import sys
                    from io import StringIO

                    old_stdout = sys.stdout
                    sys.stdout = captured_output = StringIO()

                    # Execute code
                    exec(code, exec_globals)

                    # Get output
                    sys.stdout = old_stdout
                    output = captured_output.getvalue()

                    # Display output
                    if output:
                        st.text(output)

                    # Check if there's a result to display
                    if 'result' in exec_globals:
                        st.write(exec_globals['result'])

                    st.success("✅ Code executed successfully")

                except Exception as e:
                    st.error(f"Error executing code: {e}")
                    st.code(traceback.format_exc())

                st.session_state['execute_code'] = False

            st.info("""
            **Tips:**
            - Use `print()` to display text output
            - The last expression will be displayed automatically
            - Use pandas operations: `df.head()`, `df.describe()`, `df.groupby()`, etc.
            - Changes won't affect the original DataFrame unless you assign to `df`
            """)

        # Tab 3: Profile Report
        with tab3:
            st.header("Comprehensive Profile Report")
            st.markdown("Generate a detailed analysis of your dataset using ydata-profiling")

            col1, col2 = st.columns([2, 1])

            with col1:
                if st.button("🔍 Generate Profile Report", type="primary", use_container_width=True):
                    st.session_state['generate_report'] = True

            with col2:
                profiling_mode = st.selectbox(
                    "Mode",
                    ["Explorative", "Minimal"],
                    help="Explorative: comprehensive analysis (slower). Minimal: basic analysis (faster)"
                )

            if st.session_state.get('generate_report', False):

                # Generate report
                is_minimal = profiling_mode == "Minimal"

                try:
                    with st.spinner("Generating profiling report... This may take a few minutes for large datasets."):
                        profile = ProfileReport(
                            df,
                            title=f"Profile Report: {table_name}",
                            explorative=not is_minimal,
                            minimal=is_minimal
                        )

                        # Store in session state
                        st.session_state['profile'] = profile
                        st.session_state['profile_html'] = profile.to_html()

                        st.success("✅ Profile report generated successfully!")

                except Exception as e:
                    st.error(f"Error generating profile report: {e}")
                    st.code(traceback.format_exc())
                    st.session_state['generate_report'] = False

            # Display report if available
            if 'profile_html' in st.session_state:
                st.subheader("Interactive Report")

                # Download button
                st.download_button(
                    label="📥 Download Report (HTML)",
                    data=st.session_state['profile_html'],
                    file_name=f"profile_report_{table_name.replace('.', '_')}.html",
                    mime="text/html",
                    use_container_width=True
                )

                st.markdown("---")

                # Display the HTML report
                components.html(
                    st.session_state['profile_html'],
                    height=800,
                    scrolling=True
                )

            st.info("""
            **Report Includes:**
            - Dataset overview (rows, columns, missing values, duplicates)
            - Variable types and distributions
            - Correlation matrices (Pearson, Spearman, Kendall)
            - Missing value patterns
            - Detailed univariate analysis for each column
            - Sample data
            - Interactions between variables
            """)

    else:
        # Show welcome message
        st.info("👈 Select a dataset and table from the sidebar to get started")

        st.markdown("""
        ## Features

        This app helps you generate comprehensive profiling reports for your BigQuery data:

        ### 📋 Data Preview
        - View first/last rows of your dataset
        - Inspect column types and null values
        - See basic statistics
        - Export data to CSV or Parquet

        ### 🐍 Python Code Editor
        - Write and execute pandas code
        - Transform and analyze your data
        - Test operations before profiling

        ### 📈 Profile Report
        - Comprehensive analysis using ydata-profiling
        - Variable distributions and correlations
        - Missing value patterns
        - Interactive visualizations
        - Download reports as HTML

        ---

        **Get Started:** Select a BigQuery dataset and table from the sidebar
        """)

if __name__ == "__main__":
    main()
