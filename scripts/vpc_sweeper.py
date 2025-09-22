#!/usr/bin/env python3
import boto3
import logging
from botocore.exceptions import ClientError

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def find_unattached_eips(ec2_client, region):
    """Detects allocated but unassociated Elastic IPs (causes AWS billing leaks)."""
    try:
        response = ec2_client.describe_addresses()
        unattached = [eip['PublicIp'] for eip in response.get('Addresses', []) if 'InstanceId' not in eip]
        if unattached:
            logging.warning(f"[{region}] Found {len(unattached)} unattached EIPs: {unattached}")
        return len(unattached)
    except ClientError as e:
        logging.error(f"Error reading EIPs in {region}: {e}")
        return 0

def find_available_enis(ec2_client, region):
    """Finds Elastic Network Interfaces in 'available' state (orphaned)."""
    try:
        # Using pagination for production-grade reliability
        paginator = ec2_client.get_paginator('describe_network_interfaces')
        pages = paginator.paginate(Filters=[{'Name': 'status', 'Values': ['available']}])
        
        orphan_enis = []
        for page in pages:
            for eni in page['NetworkInterfaces']:
                orphan_enis.append(eni['NetworkInterfaceId'])
                
        if orphan_enis:
            logging.info(f"[{region}] Found {len(orphan_enis)} available ENIs not attached to any compute.")
        return len(orphan_enis)
    except ClientError as e:
        logging.error(f"Error reading ENIs in {region}: {e}")
        return 0

if __name__ == "__main__":
    logging.info("Starting AWS VPC Orphan Resource Sweep...")
    
    # Defaults to standard regions, can be expanded via args
    target_regions = ['us-east-1', 'eu-west-1', 'ap-southeast-2']
    
    for region in target_regions:
        ec2 = boto3.client('ec2', region_name=region)
        find_unattached_eips(ec2, region)
        find_available_enis(ec2, region)
        
    logging.info("Sweep complete.")