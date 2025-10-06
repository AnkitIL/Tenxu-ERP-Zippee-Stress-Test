# User Distribution Control

This feature allows you to control the distribution of Saleor vs ERP users when running stress tests.

## Configuration Options

### 1. Automatic Distribution (Default)
Set `AUTO_DISTRIBUTE=true` in your environment variables:
```bash
export AUTO_DISTRIBUTE=true
export USER_COUNT=10
```
This will automatically distribute users as:
- **60% Saleor Users** (6 users)
- **40% ERP Users** (4 users)

### 2. Explicit Distribution
Set `AUTO_DISTRIBUTE=false` and specify exact counts:
```bash
export AUTO_DISTRIBUTE=false
export USER_COUNT=10
export SALEOR_USER_COUNT=7
export ERP_USER_COUNT=3
```

### 3. Environment Variables
Create a `.env` file with your configuration:
```env
# Load Testing
USER_COUNT=10
SPAWN_RATE=2
RUN_TIME=10m
ORDERS_PER_USER=3

# User Distribution
AUTO_DISTRIBUTE=false
SALEOR_USER_COUNT=6
ERP_USER_COUNT=4
```

## Usage Examples

### Example 1: 10 Users with Auto Distribution
```bash
export USER_COUNT=10
export AUTO_DISTRIBUTE=true
locust -f locustfile.py --users 10
```
Result: 6 Saleor + 4 ERP users

### Example 2: 20 Users with Custom Distribution
```bash
export USER_COUNT=20
export AUTO_DISTRIBUTE=false
export SALEOR_USER_COUNT=12
export ERP_USER_COUNT=8
locust -f locustfile.py --users 20
```
Result: 12 Saleor + 8 ERP users

### Example 3: Using the Helper Script
```bash
python run_with_distribution.py
```

## How It Works

1. **Weight-Based Distribution**: Locust uses user class weights to determine distribution
2. **Dynamic Calculation**: Weights are calculated based on your configuration
3. **Automatic Scaling**: If explicit counts exceed total users, they're scaled down proportionally

## Frontend Integration

When you select users from the frontend:
- **Total Users**: Set via `USER_COUNT` or `--users` parameter
- **Distribution**: Controlled by `AUTO_DISTRIBUTE` and explicit counts
- **Real-time**: Distribution is calculated at runtime

## Monitoring

The system logs the distribution at startup:
```
👥 User Distribution:
   🛒 Saleor Users: 6
   🏭 ERP Users: 4
   📊 Total Users: 10
```

## Best Practices

1. **Balanced Load**: Use 60/40 split for realistic load testing
2. **Order Processing**: Ensure enough ERP users to process orders created by Saleor users
3. **Resource Planning**: Consider your system's capacity when setting user counts
4. **Monitoring**: Watch the logs to ensure the distribution is working as expected
