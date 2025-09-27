#!/usr/bin/env python3

import argparse
import logging
from collections import defaultdict
from datetime import datetime
from topology_utils import get_topology_data

# Setup basic logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger()

def create_dot_file(topology, cluster_name, output_file):
    """Create a DOT file representation of the network topology"""
    current_date = datetime.now().strftime('%m/%d/%Y')
    
    with open(output_file, 'w') as f:
        f.write("// Network Topology\n")
        f.write("digraph {\n")
        f.write("\trankdir=TB\n")
        f.write(f'\tlabel="Cluster: {cluster_name}\\nDate: {current_date}"\n')
        f.write("\tlabelloc=t\n")
        f.write("\tfontsize=16\n")
        
        # Colors for different levels
        colors = {
            1: '#A7D2E8',  # Light Blue
            2: '#B8E6B3',  # Light Green  
            3: '#F7E8AC',  # Light Yellow
            'instance': '#F5B7B1'  # Light Red/Pink
        }
        
        # Group instances by AZ
        az_groups = defaultdict(list)
        for instance in topology:
            az_groups[instance['AvailabilityZone']].append(instance)
        
        # Track created nodes to avoid duplicates
        created_nodes = set()
        
        for az, instances in az_groups.items():
            # Group by network path
            network_groups = defaultdict(list)
            for instance in instances:
                network_groups[tuple(instance['NetworkNodes'])].append(instance)
            
            for network_path, instances_in_path in network_groups.items():
                # Create network level nodes
                for i, node_id in enumerate(network_path):
                    if node_id not in created_nodes:
                        level = i + 1
                        color = colors.get(level, colors[3])  # Default to level 3 color
                        f.write(f'\t"{node_id}" [label="Level {level}\\n{node_id}" fillcolor="{color}" shape=box style=filled]\n')
                        created_nodes.add(node_id)
                    
                    # Connect to previous level
                    if i > 0:
                        f.write(f'\t"{network_path[i-1]}" -> "{node_id}"\n')
                
                # Create instance nodes and connect to last network level
                for instance in instances_in_path:
                    instance_id = instance['InstanceId']
                    instance_type = instance['InstanceType']
                    f.write(f'\t"{instance_id}" [label="{instance_id}\\n{instance_type}" fillcolor="{colors["instance"]}" shape=ellipse style=filled]\n')
                    f.write(f'\t"{network_path[-1]}" -> "{instance_id}"\n')
        
        # Add AZ subgraph (optional, for visual grouping)
        for az in az_groups.keys():
            f.write(f'\tsubgraph "cluster_{az}" {{\n')
            f.write(f'\t\tfillcolor="#E8F6F3" label="AZ: {az}" style=filled\n')
            f.write('\t}\n')
        
        f.write("}\n")
    
    logger.info(f"DOT file created: {output_file}")

def main():
    parser = argparse.ArgumentParser(description='Generate AWS EC2 network topology DOT file')
    
    parser.add_argument('--json_file', help='JSON file containing describe_instance_topology response')
    parser.add_argument('--cluster_name', help='ParallelCluster name')
    parser.add_argument('--instance_type', help='EC2 instance type')
    parser.add_argument('--output', '-o', help='Output DOT file name')
    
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
            output_file = args.output
        elif args.cluster_name:
            output_file = f"{args.cluster_name}_topo"
        else:
            output_file = "topology_output"
        
        cluster_name = args.cluster_name or "Unknown"
        
        # Create DOT file
        create_dot_file(topology, cluster_name, output_file)
        
        logger.info(f"✅ Successfully generated DOT file: {output_file}")
        logger.info(f"To visualize: dot -Tpng {output_file} -o {output_file}.png")

    except Exception as e:
        logger.error(f"Error: {e}")

if __name__ == "__main__":
    main()