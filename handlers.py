"""Translation between panel notifications and EnvisaLink client commands."""
import inspect
import logging
import os
import sys
import time

from codes import (COMMAND_POLL, COMMAND_STATUS_REQUEST, COMMAND_SET_TIME_DATE, COMMAND_PARTITION_ARM_CONTROL_AWAY, COMMAND_PARTITION_ARM_CONTROL_STAY, COMMAND_PARTITION_ARM_CONTROL_ZERO_ENTRY, COMMAND_PARTITION_DISARM_CONTROL, COMMAND_VIRTUAL_KEYBOARD_CONTROL, COMMAND_KEY_PRESSED, COMMAND_CODE_SEND, NOTIFY_ACK, NOTIFY_RING_DETECTED, NOTIFY_ZONE_OPEN, NOTIFY_ZONE_RESTORED, NOTIFY_PARTITION_READY, NOTIFY_PARTITION_NOT_READY, NOTIFY_PARTITION_ARMED, NOTIFY_PARTITION_IN_ALARM, NOTIFY_PARTITION_DISARMED, NOTIFY_PARTITION_EXIT_DELAY, NOTIFY_PARTITION_ENTRY_DELAY, NOTIFY_PARTITION_BUSY, NOTIFY_PARTITION_USER_CLOSING, NOTIFY_PARTITION_SPECIAL_CLOSING, NOTIFY_PARTITION_USER_OPENING, NOTIFY_PARTITION_TROUBLE, NOTIFY_PARTITION_TROUBLE_RESTORED, NOTIFY_CODE_REQUIRED, NOTIFY_VERSION, EVL_LOGIN_REQUEST, EVL_DUMP_TIMERS, EVL_KEY_STRING, EVL_LOGIN_INTERACTION, EVL_DUMP_TIMER_RESPONSE, redact, dsc_send)
from zone_state import ZONE_CLOSED, ZONE_OPEN

logger = logging.getLogger("evl-emu")

# Option to enable PC5401 specific commands - PC5401 is an older version of IT100 with less functionality, but the protocol is almost identical
# The major difference is that PC5401 dose not have Virtual Keypad support.
PC5401 = False
# Option to remap the Stay arem command to Zero Entry arm command
REMAP_STAY_TO_ZEROENTRY = True
#the length of the code to be used at COMMAND_CODE_SEND. The requiered length mey wary on panel configuration/type 
CODE_LENGTH = 4


"""
Process messages that arrive from DSC via the serial queue.
Only runs while client is connected.
"""
def msghandler_dsc(readQueueSer, writeQueueSer, writeQueueNet, zones, curent_part):
	logger.info("Starting {} ({})".format(inspect.stack()[0][3], os.getpid()))

	try:
		while True:

			msg = readQueueSer.get()
			if (msg.__len__() > 0):

				command = str(msg[0:3])
				data = str(msg[3:msg.__len__()])
				timestamp=time.strftime("[%H:%M:%S]", time.localtime())

				# Track zone state changes
				if (command == NOTIFY_ZONE_OPEN):
					zoneobj = zones[int(data)-1]
					zoneobj.setState(ZONE_OPEN)
					zones[int(data)-1] = zoneobj
				elif (command == NOTIFY_ZONE_RESTORED):
					zoneobj = zones[int(data)-1]
					zoneobj.setState(ZONE_CLOSED)
					zones[int(data)-1] = zoneobj

				# All other messages relay to EVL
				writeQueueNet.put(dsc_send(msg))

				# Readable logging for panel-originated notifications.  Some liberty taken with deciding what's info vs. debug
				# -- Panel
				if (command == NOTIFY_ACK):
					logger.info ("Panel: ack {}".format(data))
				elif (command == NOTIFY_VERSION):
					logger.info("Panel: version {}".format(data))
				elif (command == NOTIFY_CODE_REQUIRED):
					if (len(data) > 1):
						logger.info("Panel: code required. Partition {}, {} digits".format(int(data[0]), int(data[1])))
						curent_part.set(data[0])
					else:
						logger.info("Panel: code required.")
				elif (command == NOTIFY_RING_DETECTED):
					logger.info("Panel: ring detected")
				# -- Zones
				elif (command == NOTIFY_ZONE_OPEN):
					logger.debug("Panel: zone {} open".format(int(data)))
				elif (command == NOTIFY_ZONE_RESTORED):
					logger.debug("Panel: zone {} restored".format(int(data)))
				# -- Partitions
				elif (command == NOTIFY_PARTITION_BUSY):
					logger.info("Panel: partition {} busy".format(int(data)))
				elif (command == NOTIFY_PARTITION_TROUBLE):
					logger.info("Panel: partition {} trouble".format(int(data)))
				elif (command == NOTIFY_PARTITION_TROUBLE_RESTORED):
					logger.info("Panel: partition {} trouble restored".format(int(data)))
				elif (command == NOTIFY_PARTITION_ARMED):
					logger.info("Panel: partition {} armed (mode {})".format(int(data[0]), int(data[1])))
				elif (command == NOTIFY_PARTITION_IN_ALARM):
					logger.info("Panel: partition {} in alarm".format(int(data)))
				elif (command == NOTIFY_PARTITION_DISARMED):
					logger.info("Panel: partition {} disarmed".format(int(data)))
				elif (command == NOTIFY_PARTITION_EXIT_DELAY):
					logger.info("Panel: partition {} doing exit delay".format(int(data)))
				elif (command == NOTIFY_PARTITION_ENTRY_DELAY):
					logger.info("Panel: partition {} doing entry delay".format(int(data)))
				elif (command == NOTIFY_PARTITION_SPECIAL_CLOSING):
					logger.info("Panel: partition {} special closing (armed)".format(int(data)))
				# (debug messages)
				elif (command == NOTIFY_PARTITION_READY):
					logger.debug("Panel: partition {} ready".format(int(data)))
				elif (command == NOTIFY_PARTITION_NOT_READY):
					logger.debug("Panel: partition {} not ready".format(int(data)))
				elif (command == NOTIFY_PARTITION_USER_OPENING):
					logger.debug("Panel: partition {} opened (disarmed) by user {}".format(int(data[0]), int(data[1:])))
				elif (command == NOTIFY_PARTITION_USER_CLOSING):
					logger.debug("Panel: partition {} armed by user {}".format(int(data[0]), int(data[1:])))
				# -- Everything else
				else:
					logger.info("Panel: {}:{}".format(command, data))

	except KeyboardInterrupt:
		pass
	except:
		logger.debug("Caught exception in {}: {} ({})".format(inspect.stack()[0][3], sys.exc_info()[0], os.getpid()))
		raise
	logger.info("Exiting {} ({})".format(inspect.stack()[0][3], os.getpid()))
	return None


"""
Process messages that arrive from the EVL client via the network queue
Only runs while client is connected.
"""
def msghandler_evl(readQueueNet, writeQueueNet, writeQueueSer, zones, curent_part):
	logger.info("Starting {} ({})".format(inspect.stack()[0][3], os.getpid()))

	try:
		while True:
			msg = readQueueNet.get()
			if (msg.__len__() > 0):

				# Print incoming message
				timestamp=time.strftime("[%H:%M:%S]", time.localtime())

				# Decode message and handle it as appropriate
				command = str(msg[0:3])
				data = str(msg[3:(msg.__len__())])

				# --------------------------------------------------------------------------------
				# Message handlers
				# This needs to intercept EVL-specific messages and not send those to the panel
				# --------------------------------------------------------------------------------

				# Send ACK message unless we're specifically polling the panel, in which case the panel will repond on its own.
				if (command != COMMAND_POLL):
					writeQueueNet.put(dsc_send(NOTIFY_ACK + command))

				timestamp=time.strftime("[%H:%M:%S]", time.localtime())
				# Login
				# - This shouldn't generally happen since login is handled before this starts up.
				if (command == EVL_LOGIN_REQUEST):
					logger.info("Client: EVL login request, replying with login success message")
					writeQueueNet.put(dsc_send(EVL_LOGIN_INTERACTION + "1"))
				# Dump timers
				elif (command == EVL_DUMP_TIMERS):
					logger.info("Client: EVL refresh zone timers")
					timermsg = ""
					for z in zones:
						timermsg += z.getTimer()
					writeQueueNet.put(dsc_send(EVL_DUMP_TIMER_RESPONSE + timermsg))
				# Key sequence
				# - Enables virtual keypad only while code is being sent
				elif (command == EVL_KEY_STRING):
					logger.info("Client: EVL virtual keypress")
					writeQueueSer.put(dsc_send(COMMAND_VIRTUAL_KEYBOARD_CONTROL + '1'))
					time.sleep(0.5)
					for c in data[1:]:
						keypress = dsc_send(COMMAND_KEY_PRESSED + c)
						writeQueueSer.put(keypress)
						time.sleep(0.25)
						keypress = dsc_send(COMMAND_KEY_PRESSED + '^')
						writeQueueSer.put(keypress)
						time.sleep(0.25)
					writeQueueSer.put(dsc_send(COMMAND_VIRTUAL_KEYBOARD_CONTROL + '0'))
				# Code padding (most commands require 6 digits, 4-digit codes need two zeros appended.
				# -- Partition disarm
				elif (command == COMMAND_PARTITION_DISARM_CONTROL):
					#logger.info("Client: disarm partition {} with code {}".format(data[0], data[1:]))
					logger.info("Client: disarm partition {} with code".format(data[0]))
					disarm_zone = data[0]
					disarm_code = data[1:]
					if (len(disarm_code)  == 4):
						disarm_code += '00'
					writeQueueSer.put(dsc_send(command + disarm_zone + disarm_code))
				# -- Code request
				elif (command == COMMAND_CODE_SEND):
					#logger.info("Client: sending code {}".format(data))
					logger.info("Client: sending code")
					if (CODE_LENGTH == 6) and (len(data)  == 4):
						data += '00'
					if curent_part.get() != '0':
						data = curent_part.get() + data
						curent_part.set('0')
					writeQueueSer.put(dsc_send(command + data))
				# Customizations
				# - Change "arm stay" to "arm zero entry delay"
				elif (command == COMMAND_PARTITION_ARM_CONTROL_STAY):
					if (REMAP_STAY_TO_ZEROENTRY == True):
						logger.info("Client: arm partition (zero entry)")
						writeQueueSer.put(dsc_send(COMMAND_PARTITION_ARM_CONTROL_ZERO_ENTRY + data))
					else:
						logger.info("Client: arm partition (Stay)")
						writeQueueSer.put(dsc_send(COMMAND_PARTITION_ARM_CONTROL_STAY + data))
				# All other messages just relay to DSC as-is
				else:
					writeQueueSer.put(dsc_send(msg))

					# Nice logging for client-originated commands
					if (command == COMMAND_POLL):
						logger.info ("Client: Poll/Keepalive")
					elif (command == COMMAND_STATUS_REQUEST):
						logger.info ("Client: Status request")
					elif (command == COMMAND_PARTITION_ARM_CONTROL_AWAY):
						logger.info ("Client: Arm partition (away)")
					elif (command == COMMAND_SET_TIME_DATE):
						logger.info ("Client: Set time on panel (hhmmMMDDYY): {}".format(data))
					else:
						logger.info("Client: {}".format(redact(msg)))

	except KeyboardInterrupt:
		pass
	except:
		logger.debug("Caught exception in {}: {} ({})".format(inspect.stack()[0][3], sys.exc_info()[0], os.getpid()))
		raise
	logger.info("Exiting {} ({})".format(inspect.stack()[0][3], os.getpid()))
	return None
