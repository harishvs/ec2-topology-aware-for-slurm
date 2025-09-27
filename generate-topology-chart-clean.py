#!/usr/bin/env python3

import graphviz
import argparse
import logging
import os
import shutil
from collections import defaultdict
from datetime import datetime
from topology_utils import get_topology_data

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger()

def create_visualization(topology, cluster_name, output_file='network_topology'):
    """Create a visual representation of the network topology"""
    # Try to find graphviz executable
    dot_path = shutil.which('dot')
    if not dot_path:
        # Try common locations
        common_paths = ['/usr/bin/dot', '/usr/local/bin/dot', '/opt/homebrew/bin/dot']
        for path in common_paths:
            if os.path.exists(path):
                dot_path = path
                break
    
    if dot_path:
        # Set the path for graphviz
        os.environ['PATH'] = os.path.dirname(dot_path) + ':' + os.environ.get('PATH', '')
    
    dot = graphviz.Digraph(comment='Network Topology')
    dot.attr(rankdir='TB')  # Top to bottom layout

    # Add title with cluster name and date
    current_date = datetime.now().strftime('%m/%d/%Y')
    dot.attr(label=f'Cluster: {cluster_name}\\nDate: {current_date}')
    dot.attr(labelloc='t')  # Place label at top
    dot.attr(fontsize='16')

    # Colors for different levels
    colors = {
        'level1': '#A7D2E8',  # Light Blue
        'level2': '#B8E6B3',  # Light Green
        'level3': '#F7E8AC',  # Light Yellow
        'instance': '#F5B7B1',  # Light Red/Pink
        'az_background': '#F0F3F4'  # Very Light Gray
    }

    # Group instances by AZ
    az_groups = defaultdict(list)
    for instance in topology:
        az_groups[instance['AvailabilityZone']].append(instance)

    # Create visualization for each AZ
    for az, instances in az_groups.items():
        with dot.subgraph(name=f'cluster_{az}') as az_cluster:
            az_cluster.attr(label=f'AZ: {az}', style='filled', fillcolor='#E8F6F3')
            
            # Group instances by their network path
            network_groups = defaultdict(list)
            for instance in instances:
                network_groups[tuple(instance['NetworkNodes'])].append(instance)

            # Create nodes and connections
            for network_path, instances_in_path in network_groups.items():
                # Create network level nodes
                for i, node_id in enumerate(network_path):
                    color = colors[f'level{i+1}']
                    label = f'Level {i+1}\\n{node_id}'
                    dot.node(node_id, label, shape='box', style='filled', fillcolor=color)
                    
                    # Connect to previous level
                    if i > 0:
                        dot.edge(network_path[i-1], node_id)

                # Create instance nodes
                for instance in instances_in_path:
                    instance_id = instance['InstanceId']
                    label = f'{instance_id}\\n{instance["InstanceType"]}'
                    dot.node(instance_id, label, shape='ellipse', 
                            style='filled', fillcolor=colors['instance'])
                    dot.edge(network_path[-1], instance_id)

    # Generate the visualization
    dot.render(output_file, format='png', cleanup=True)
    logger.info(f'Visualization saved as {output_file}.png')

def main():
    parser = argparse.ArgumentParser(description='Generate AWS EC2 network topology visualization')
    
    parser.add_argument('--json_file', help='JSON file containing describe_instance_topology response')
    parser.add_argument('--cluster_name', help='ParallelCluster name')
    parser.add_argument('--instance_type', help='EC2 instance type')
    parser.add_argument('--output', '-o', help='Output file name (without extension)')
    
    args = parser.parse_args()

    # Validate arguments - either json_file OR both cluster_name and instance_type
    if not args.json_file and (not args.cluster_name or not args.instance_type):
        parser.error("Either --json_file OR both --cluster_name and --instance_type are required")
    
    if args.json_file and (args.cluster_name or args.instance_type):
        parser.error("Cannot use --json_file with --cluster_name or --instance_type")

    try:
        # Get topology data
        topology = get_topology_data(
            json_file=args.json_file,
            cluster_name=args.cluster_name,
            instance_type=args.instance_type
        )
        
        if not topology:
            logger.error("Could not retrieve topology information")
            return

        # Determine output filename and cluster name
        if args.output:
            output_filename = args.output
        elif args.cluster_name:
            output_filename = f"{args.cluster_name}_topo"
        else:
            output_filename = "topology_chart"
        
        cluster_name = args.cluster_name or "Unknown"
        
        # Create visualization
        create_visualization(topology, cluster_name, output_filename)

    except Exception as e:
        logger.error(f"Error: {e}")

if __name__ == "__main__":
    main()