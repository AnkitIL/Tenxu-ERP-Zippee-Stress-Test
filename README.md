# Saleor-ERP Stress Testing Suite

A comprehensive stress testing framework for Saleor e-commerce platform and ERP system integration.

## Overview

This testing suite simulates real-world user behavior across two main flows:

1. **Saleor Flow**: User registration, login, address management, cart operations, and order creation
2. **ERP Flow**: Order processing, DN number retrieval, and additional ERP operations

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────────┐
│   Saleor    │ ──► │     ERP    │ ──► │   Order Store    │
│   Users     │     │   Users    │     │   Coordinator    │
└─────────────┘     └─────────────┘     └─────────────────┘
```

## Features

- **Configurable User Management**: Generate and manage test user credentials
- **Order Coordination**: Seamless handoff between Saleor and ERP systems
- **GraphQL Integration**: Full Saleor GraphQL mutation support
- **Realistic User Behavior**: Simulated delays and realistic workflows
- **Comprehensive Monitoring**: Detailed logging and statistics

## Quick Start

### 1. Installation

```bash
pip install -r requirements.txt
```

### 2. Configuration

Copy and modify the environment variables:

```bash
# Set your API endpoints
export SALEOR_BASE_URL="https://your-saleor-api"
export SALEOR_GRAPHQL_ENDPOINT="https://your-saleor-api/graphql/"
export ERP_BASE_URL="https://your-erp-api"

# Configure load testing
export USER_COUNT=50
export SPAWN_RATE=5
export RUN_TIME="10m"
export ORDERS_PER_USER=3
```

### 3. Generate User Credentials

```bash
python -c "
from utils.user_manager import user_manager
from config.settings import settings
user_manager.generate_user_credentials(settings.users.CREDENTIALS_COUNT)
print(f'Generated {user_manager.get_user_count()} user credentials')
"
```

### 4. Run Tests

```bash
# Run with default configuration
locust -f locustfile.py

# Run with specific user counts
locust -f locustfile.py --users 100 --spawn-rate 10 --run-time 30m

# Run with custom host
locust -f locustfile.py --host https://your-saleor-api
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SALEOR_BASE_URL` | Saleor API base URL | `https://your-saleor-api` |
| `SALEOR_GRAPHQL_ENDPOINT` | Saleor GraphQL endpoint | `https://your-saleor-api/graphql/` |
| `ERP_BASE_URL` | ERP API base URL | `https://your-erp-api` |
| `USER_COUNT` | Number of concurrent users | `50` |
| `SPAWN_RATE` | Users spawned per second | `5` |
| `RUN_TIME` | Test duration | `10m` |
| `ORDERS_PER_USER` | Orders per user | `3` |
| `GENERATE_CREDENTIALS` | Auto-generate user credentials | `true` |
| `CREDENTIALS_COUNT` | Number of credentials to generate | `100` |

### User Credentials

User credentials are automatically generated and stored in `user_credentials.json`. Each user includes:

- Email and password
- First and last name
- Phone number
- Address information

## Test Flows

### Saleor Flow

1. **User Registration**: Register new users with GraphQL mutations
2. **User Login**: Authenticate users and obtain tokens
3. **Address Management**: Add shipping addresses
4. **Cart Operations**: Add products to cart
5. **Order Creation**: Complete checkout and create orders
6. **Order Storage**: Store order IDs for ERP processing

### ERP Flow

1. **Order Retrieval**: Get pending orders from coordination system
2. **ERP Order Creation**: Create orders in ERP system
3. **DN Number Generation**: Retrieve delivery note numbers
4. **Additional Operations**:
   - Update order status
   - Generate shipping labels
   - Update inventory
   - Send notifications

## Monitoring

### Real-time Statistics

- Order creation rate
- Order processing rate
- Error rates
- Response times

### Logging

Comprehensive logging includes:
- User actions
- API requests/responses
- Error tracking
- Performance metrics

## File Structure

```
project/
├── locustfile.py              # Main test file
├── requirements.txt           # Dependencies
├── config/
│   └── settings.py           # Configuration management
├── users/
│   ├── saleor_user.py        # Saleor user simulation
│   └── erp_user.py           # ERP user simulation
├── utils/
│   ├── user_manager.py       # User credential management
│   └── order_coordinator.py  # Order coordination
└── user_credentials.json     # Generated user credentials
```

## Advanced Usage

### Custom User Behavior

Modify user classes to implement custom behavior:

```python
class CustomSaleorUser(SaleorUser):
    @task(weight=5)
    def custom_workflow(self):
        # Your custom logic here
        pass
```

### Custom Metrics

Add custom metrics for business KPIs:

```python
from locust import events

@events.request.add_listener
def on_request(request_type, name, response_time, **kwargs):
    # Custom metric collection
    pass
```

## Troubleshooting

### Common Issues

1. **Authentication Failures**: Check API endpoints and credentials
2. **GraphQL Errors**: Verify mutation syntax and variables
3. **Order Coordination**: Ensure proper order ID storage
4. **Performance Issues**: Adjust user count and spawn rate

### Debug Mode

Enable detailed logging:

```bash
export LOG_LEVEL=DEBUG
locust -f locustfile.py --logfile=locust.log
```

## Contributing

1. Follow the existing code structure
2. Add comprehensive logging
3. Include error handling
4. Update documentation

## License

This project is licensed under the MIT License.