# Connect Home Assistant

Home Assistant is optional. HouseCairn works fully without it.

## Two ways to use them together

- **The Home Assistant app** runs HouseCairn inside Home Assistant and opens it in the sidebar.
  See the [Home Assistant app](https://github.com/HouseCairn/home-assistant-addons).
- **The integration**, installed with HACS, shows the tasks of a home as sensors and a to-do
  list in Home Assistant, and can mark a task done. See the
  [integration](https://github.com/HouseCairn/home-assistant-housecairn).

## Give it a token

The integration needs a token that you create in HouseCairn.

1. Open **More**, then **API tokens**, and create a token (see [API tokens](../screens/api-tokens.md)).
2. Name it, for example *Home Assistant*, and choose the home it may open.
3. Tick **Read** to show the tasks. Add **Write** to mark them done from Home Assistant.

The token never does more than you. Revoke it on the same page if you stop using it.

## Count by use

A task can come back by use: every 500 hours of a heat pump, for example. An automation of
Home Assistant can send the counter of the device to the task, with a token that has **Post
events** only. Send a counter that only goes up: a lower value is read as a reset.

## Reminders

Reminders do not go through Home Assistant. See [Be reminded](../guides/notifications.md).

More on [integrations](../integrations/index.md).
