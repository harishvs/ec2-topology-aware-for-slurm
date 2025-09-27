#!/usr/bin/env python3

import boto3
import logging
import os
import requests
import json

logger = logging.getLogger(__name__)

def get_aws_region():
    """Get AWS region from environment or EC2 metadata"""
    # Try environment variables first
    region = os.environ.get('AWS_DEFAULT_REGION') or os.environ.get('AWS_REGION')
    
    if region:
        return region
    
    # Try to get from EC2 metadata
    try:
        token_response = requests.put(
            'http://169.254.169.254/latest/api/token',
            headers={'X-aws-ec2-metadata-token-ttl-seconds': '21600'},
            timeout=2
        )
        if token_response.status_code == 200:
            token = token_response.text
            region_response = requests.get(
                'http://169.254.169.254/latest/meta-data/placement/region',
                headers={'X-aws-ec2-metadata-token': token},
                timeout=2
            )
            if region_response.status_code == 200:
                return region_response.text
    except Exception as e:
        logger.warning('Could not get region from metadata: %s', e)
    
    # Default fallback
    logger.warning('Could not determine AWS region, defaulting to us-east-1')
    return 'us-east-1'

def load_topology_from_file(file_path):
    """Load topology data from JSON file"""
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        # Handle different possible formats
        if 'Instances' in data:
            # Direct describe_instance_topology response
            return data['Instances']
        elif isinstance(data, list):
            # List of instances directly
            return data
        else:
            logger.error("Invalid JSON format. Expected 'Instances' key or list of instances")
            return None
            
    except FileNotFoundError:
        logger.error(f"File not found: {file_path}")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON format: {e}")
        return None
    except Exception as e:
        logger.error(f"Error reading file: {e}")
        return None

def get_cluster_instances(cluster_name, instance_type):
    """Get running compute instances from a specific cluster"""
    region = get_aws_region()
    logger.info('Using AWS region: %s', region)
    client = boto3.client('ec2', region_name=region)
    
    response = client.describe_instances(
        Filters=[
            {'Name': 'instance-type', 'Values': [instance_type]},
            {'Name': 'instance-state-name', 'Values': ['running']},
            {'Name': 'tag:parallelcluster:cluster-name', 'Values': [cluster_name]},
            {'Name': 'tag:parallelcluster:node-type', 'Values': ['Compute']}
        ]
    )

    instances = []
    for reservation in response['Reservations']:
        instances.extend(reservation['Instances'])

    logger.info(f'Found {len(instances)} instances in cluster {cluster_name}')
    return [instance['InstanceId'] for instance in instances]

def get_topology(instance_ids):
    """Get network topology for the specified instances"""
    region = get_aws_region()
    client = boto3.client('ec2', region_name=region)
    topology = []
    
    # Process instance IDs in batches of 100
    for i in range(0, len(instance_ids), 100):
        batch = instance_ids[i:i+100]
        
        response = client.describe_instance_topology(InstanceIds=batch)
        topology.extend(response['Instances'])

        # Get additional pages if any
        while 'NextToken' in response:
            response = client.describe_instance_topology(
                InstanceIds=batch,
                NextToken=response['NextToken']
            )
            topology.extend(response['Instances'])

    logger.info(f'Retrieved topology for {len(topology)} instances')
    return topology

def get_topology_data(json_file=None, cluster_name=None, instance_type=None):
    """Get topology data from either JSON file or AWS API"""
    if json_file:
        logger.info(f"Loading topology from file: {json_file}")
        return load_topology_from_file(json_file)
    else:
        logger.info(f"Getting instances for cluster: {cluster_name}")
        instance_ids = get_cluster_instances(cluster_name, instance_type)
        if not instance_ids:
            logger.error("No instances found in cluster")
            return None
        return get_topology(instance_ids)