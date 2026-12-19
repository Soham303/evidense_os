#!/usr/bin/env python3
import sys
import os

# Add the project root to the path
sys.path.insert(0, '/home/soham303/Data/Programming/Projects/EvidenseOs')

from app.models import Base
print('Models imported successfully')
print('Tables:', list(Base.metadata.tables.keys())[:10])