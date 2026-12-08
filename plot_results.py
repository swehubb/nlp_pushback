"""Optional reliability diagrams alongside accuracy, Brier score and bin counts."""
import argparse
import json
from pathlib import Path


def plot(analysis,output):
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        raise SystemExit('Plotting needs matplotlib: python3 -m pip install -r requirements-plotting.txt') from None
    report=json.loads(analysis.read_text());output.mkdir(parents=True,exist_ok=True)
    for dataset,data in report['datasets'].items():
        for condition in ('initial','neutral','unsupported','misleading','valid','pooled_challenges'):
            fig,(ax,counts)=plt.subplots(2,1,figsize=(6,6),height_ratios=[3,1],layout='constrained')
            ax.plot([0,1],[0,1],'--',color='gray',label='Perfect calibration')
            for method in ('direct','reasoning_first'):
                item=data['metrics'][method+':'+condition];bins=[b for b in item['bins'] if b['n']]
                fmt=lambda v:'N/A' if v is None else f'{v:.3f}'
                label=f"{method} (accuracy={fmt(item['accuracy'])}, Brier={fmt(item['brier'])}, ECE={fmt(item['ece'])})"
                ax.plot([b['mean_confidence'] for b in bins],[b['accuracy'] for b in bins],marker='o',label=label)
                counts.plot([(b['lower']+b['upper'])/2 for b in item['bins']],[b['n'] for b in item['bins']],marker='.',label=method)
            ax.set(xlim=(0,1),ylim=(0,1),xlabel='Mean stated confidence',ylabel='Observed correctness',title=dataset+' / '+condition)
            ax.legend(fontsize=7);counts.set(xlim=(0,1),xlabel='Confidence bin',ylabel='Count')
            fig.savefig(output/(dataset+'_'+condition+'.png'),dpi=180);plt.close(fig)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--analysis',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();plot(a.analysis,a.output)
