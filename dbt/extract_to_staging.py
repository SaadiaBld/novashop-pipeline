# script de copie des tables de la bdd postgres OLTP vers la bdd postgres OLAP (staging)

import os
import pandas as pd
import psycopg2
from db import conn, cur

