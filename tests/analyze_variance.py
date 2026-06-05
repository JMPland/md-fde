#!/usr/bin/env python3
"""
Variance Analysis Script
Runs the pipeline multiple times and analyzes classification stability
"""

import json
import subprocess
import sys
from pathlib import Path
from collections import defaultdict
from datetime import datetime

def run_pipeline(run_number: int, output_file: str):
    """Run the pipeline and return the output file path"""
    print(f"\n{'='*60}")
    print(f"RUN {run_number}/10")
    print(f"{'='*60}")
    
    result = subprocess.run(
        ["uv", "run", "python", "src/run_pipeline.py", "--csv", "data/inputs/data.csv", "--output", output_file],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        print(f"ERROR in run {run_number}:")
        print(result.stderr)
        return None
    
    return output_file

def load_results(file_path: str):
    """Load JSON results from a file"""
    with open(file_path) as f:
        return json.load(f)

def analyze_variance(all_runs: list):
    """Analyze variance across all runs"""
    print(f"\n{'='*80}")
    print("VARIANCE ANALYSIS RESULTS")
    print(f"{'='*80}\n")
    
    # Collect data by application ID
    app_data = defaultdict(lambda: {
        'risk_levels': [],
        'confidences': [],
        'brief_reasoning': []
    })
    
    for run_idx, run_data in enumerate(all_runs, 1):
        for app in run_data:
            app_id = app['application_id']
            app_data[app_id]['risk_levels'].append(app['risk_level'])
            app_data[app_id]['confidences'].append(app['confidence'])
            app_data[app_id]['brief_reasoning'].append(app['brief_reasoning'][:100])  # First 100 chars
    
    # Analyze stability
    test_cases = ['APP-2026-0303', 'APP-2026-0307', 'APP-2026-0313', 'APP-2026-0315']
    
    print("=" * 80)
    print("TEST CASE STABILITY ANALYSIS")
    print("=" * 80)
    
    for app_id in test_cases:
        data = app_data[app_id]
        risk_levels = data['risk_levels']
        confidences = data['confidences']
        
        # Count risk level occurrences
        risk_counts = defaultdict(int)
        for level in risk_levels:
            risk_counts[level] += 1
        
        # Calculate confidence stats
        avg_conf = sum(confidences) / len(confidences)
        min_conf = min(confidences)
        max_conf = max(confidences)
        conf_range = max_conf - min_conf
        
        # Stability check
        is_stable = len(risk_counts) == 1  # All same classification
        
        print(f"\n{app_id}:")
        print(f"  Risk Level Distribution: {dict(risk_counts)}")
        print(f"  Stability: {'✅ STABLE' if is_stable else '⚠️  VARIANCE DETECTED'}")
        print(f"  Confidence: avg={avg_conf:.3f}, min={min_conf:.2f}, max={max_conf:.2f}, range={conf_range:.3f}")
    
    print("\n" + "=" * 80)
    print("ALL APPLICATIONS SUMMARY")
    print("=" * 80)
    
    stable_count = 0
    variance_count = 0
    
    for app_id in sorted(app_data.keys()):
        data = app_data[app_id]
        risk_levels = data['risk_levels']
        
        # Count unique classifications
        unique_classifications = len(set(risk_levels))
        
        if unique_classifications == 1:
            stable_count += 1
            status = "✅ STABLE"
        else:
            variance_count += 1
            status = "⚠️  VARIANCE"
            
        risk_counts = defaultdict(int)
        for level in risk_levels:
            risk_counts[level] += 1
        
        confidences = data['confidences']
        avg_conf = sum(confidences) / len(confidences)
        conf_range = max(confidences) - min(confidences)
        
        print(f"{app_id}: {status} | {dict(risk_counts)} | conf_avg={avg_conf:.2f}, range={conf_range:.3f}")
    
    print(f"\n{'='*80}")
    print(f"OVERALL STABILITY: {stable_count}/15 stable ({stable_count/15*100:.1f}%)")
    print(f"VARIANCE DETECTED: {variance_count}/15 applications ({variance_count/15*100:.1f}%)")
    print(f"{'='*80}\n")
    
    return {
        'stable_count': stable_count,
        'variance_count': variance_count,
        'app_data': dict(app_data)
    }

def main():
    """Main execution"""
    num_runs = 10
    output_dir = Path("data/outputs/variance_analysis")
    output_dir.mkdir(exist_ok=True, parents=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    print(f"Starting variance analysis with {num_runs} runs...")
    print(f"Output directory: {output_dir}")
    
    all_runs = []
    
    # Run pipeline multiple times
    for i in range(1, num_runs + 1):
        output_file = output_dir / f"run_{i}_{timestamp}.json"
        
        result_file = run_pipeline(i, str(output_file))
        
        if result_file:
            results = load_results(result_file)
            all_runs.append(results)
            print(f"✓ Run {i} complete: {len(results)} applications processed")
        else:
            print(f"✗ Run {i} failed")
            sys.exit(1)
    
    # Analyze variance
    analysis = analyze_variance(all_runs)
    
    # Save analysis results
    analysis_file = output_dir / f"variance_analysis_{timestamp}.json"
    with open(analysis_file, 'w') as f:
        json.dump(analysis, f, indent=2)
    
    print(f"\n✓ Variance analysis complete!")
    print(f"✓ Results saved to: {analysis_file}")

if __name__ == "__main__":
    main()
