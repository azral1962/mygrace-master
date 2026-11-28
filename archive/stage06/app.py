import streamlit as st
import pandas as pd
from benchmark import run
st.title('MyGRACE Paper 01 — Mini Lab')
st.caption('Synthetic claim-level benchmark; no human or LLM performance claims.')
n=st.slider('Cases per scenario',5,100,20); budget=st.slider('Validation budget',0,5,2)
if st.button('Run benchmark'):
    st.session_state['results']=pd.DataFrame(run(n,budget))
if 'results' in st.session_state:
    df=st.session_state['results']; scenario=st.selectbox('Scenario',['all']+sorted(df.scenario.unique().tolist())); view=df if scenario=='all' else df[df.scenario==scenario]
    summary=view.groupby('method')[['precision','recall','questions','unauthorized','stale','published']].mean();st.dataframe(summary);st.bar_chart(summary[['precision','recall']]);st.download_button('Export CSV',df.to_csv(index=False),'results.csv')
