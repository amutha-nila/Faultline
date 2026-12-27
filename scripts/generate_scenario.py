import argparse
from faultline.scenarios import generate_scenario

p=argparse.ArgumentParser(description='Generate labelled synthetic Faultline scenario data.')
p.add_argument('scenario', choices=[f'S{i:02}' for i in range(1,11)])
p.add_argument('--days', type=int, default=90)
p.add_argument('--seed', type=int, default=42)
p.add_argument('--output', default=None)
a=p.parse_args()
out=a.output or f'data/{a.scenario.lower()}_synthetic.csv'
df=generate_scenario(a.scenario, seed=a.seed, days=a.days)
df.to_csv(out,index=False)
print(f'Wrote {len(df)} labelled synthetic rows to {out}')
